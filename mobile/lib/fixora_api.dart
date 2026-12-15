import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:path_provider/path_provider.dart';

typedef RequestDraft = ({
  int? building,
  int? room,
  int? category,
  String description,
  XFile? photo,
});

typedef ResultPage<T> = ({List<T> items, int? total, int? nextPage});

class ApiError implements Exception {
  const ApiError(this.message, [this.status]);
  final String message;
  final int? status;
}

class ReferenceOption {
  const ReferenceOption(this.id, this.name);

  ReferenceOption.fromJson(Map<String, dynamic> json)
    : id = json['id'] as int,
      name = '${json['code']} — ${json['name']}';

  final int id;
  final String name;
}

class RequestSummary {
  const RequestSummary({
    required this.id,
    required this.reference,
    required this.status,
    required this.description,
    this.serverTitle,
    this.submittedAt,
    required this.priority,
    required this.roomName,
    required this.categoryName,
    this.acknowledged = false,
  });
  factory RequestSummary.fromJson(Map<String, dynamic> json) => RequestSummary(
    id: json['id'] as int,
    reference: json['reference'] as String,
    status: json['status'] as String,
    description: json['description'] as String,
    serverTitle: json['title'] as String?,
    submittedAt: DateTime.tryParse(json['submitted_at'] as String? ?? ''),
    priority: json['priority'] as String? ?? 'normal',
    roomName: json['room_name'] as String? ?? 'Room unavailable',
    categoryName: json['category_name'] as String? ?? 'Category unavailable',
    acknowledged: json['acknowledged_at'] != null,
  );
  final int id;
  final String reference;
  final String status;
  final String description;
  final String? serverTitle;
  final DateTime? submittedAt;
  final String priority;
  final String roomName;
  final String categoryName;
  final bool acknowledged;

  String get title {
    final supplied = serverTitle;
    if (supplied != null && supplied.trim().isNotEmpty) return supplied;
    final summary = description.trim().replaceAll(RegExp(r'\s+'), ' ');
    if (summary.isEmpty) return 'Maintenance request';
    final characters = summary.runes;
    return characters.length <= 72
        ? summary
        : '${String.fromCharCodes(characters.take(71)).trimRight()}…';
  }
}

class NotificationItem {
  const NotificationItem({
    required this.id,
    required this.kind,
    required this.reference,
    this.requestTitle = 'Maintenance request',
    this.requestId,
    this.roomName,
    this.eventStatus,
    this.createdAt,
    required this.read,
  });
  factory NotificationItem.fromJson(Map<String, dynamic> json) =>
      NotificationItem(
        id: json['id'] as int,
        kind: json['kind'] as String,
        reference: json['reference'] as String,
        requestTitle: json['request_title'] as String? ?? 'Maintenance request',
        requestId: json['request_id'] as int?,
        roomName: json['room_name'] as String?,
        eventStatus: json['event_status'] as String?,
        createdAt: DateTime.tryParse(json['created_at'] as String? ?? ''),
        read: json['read_at'] != null,
      );
  final int id;
  final String kind;
  final String reference;
  final String requestTitle;
  final int? requestId;
  final String? roomName;
  final String? eventStatus;
  final DateTime? createdAt;
  final bool read;
}

class AttachmentItem {
  const AttachmentItem({
    required this.id,
    required this.purpose,
    required this.createdAt,
  });
  factory AttachmentItem.fromJson(Map<String, dynamic> json) => AttachmentItem(
    id: json['id'] as int,
    purpose: json['purpose'] as String,
    createdAt: json['created_at'] as String,
  );
  final int id;
  final String purpose;
  final String createdAt;
}

class SessionExpired extends ApiError {
  const SessionExpired() : super('Your session expired. Sign in again.', 401);
}

class SubmissionUnconfirmed extends ApiError {
  const SubmissionUnconfirmed()
    : super(
        'Fixora could not confirm the upload. Check the submission before trying again.',
      );
}

class _Session {
  const _Session(this.access, this.refresh, this.role, this.userId);

  factory _Session.fromJson(Map<String, dynamic> data) => _Session(
    data['access'] as String,
    data['refresh'] as String,
    data['role'] as String,
    data['userId'] as int?,
  );

  final String access;
  final String refresh;
  final String role;
  final int? userId;

  Map<String, Object?> toJson() => {
    'access': access,
    'refresh': refresh,
    'role': role,
    'userId': userId,
  };
}

class FixoraApi extends ChangeNotifier {
  FixoraApi({
    http.Client? client,
    this._storage = const FlutterSecureStorage(),
    this._timeout = const Duration(seconds: 20),
    this._draftDirectory = getApplicationSupportDirectory,
  }) : _client = client ?? http.Client();

  static const _baseUrl = String.fromEnvironment(
    'FIXORA_API_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1/',
  );
  static const _sessionKey = 'fixora.session';
  static const _legacyKeys = ['fixora.access', 'fixora.refresh', 'fixora.role'];

  final http.Client _client;
  final FlutterSecureStorage _storage;
  final Duration _timeout;
  final Future<Directory> Function() _draftDirectory;
  _Session? _session;
  int _sessionVersion = 0;
  int? _legacyAccountId;
  Future<void>? _refreshing;
  Future<void> _storageTail = Future.value();

  String? get role => _session?.role;
  bool get signedIn => _session != null;
  int get sessionVersion => _sessionVersion;

  Future<void> _queueStorage(Future<void> Function() write) {
    final pending = _storageTail.then((_) => write());
    _storageTail = pending.then<void>(
      (_) {},
      onError: (Object _, StackTrace _) {},
    );
    return pending;
  }

  Future<void> _deleteLegacySession() async {
    for (final key in _legacyKeys) {
      await _storage.delete(key: key);
    }
  }

  Future<void> _saveSession(_Session value) => _queueStorage(
    () => _storage.write(key: _sessionKey, value: jsonEncode(value.toJson())),
  );

  Future<bool> restoreSession() async {
    final version = _sessionVersion;
    final stored = await _storage.read(key: _sessionKey);
    _Session? candidate;
    if (stored != null) {
      try {
        candidate = _Session.fromJson(
          jsonDecode(stored) as Map<String, dynamic>,
        );
      } on FormatException {
        candidate = null;
      } on TypeError {
        candidate = null;
      }
    } else {
      final previous = await Future.wait(
        _legacyKeys.map((key) => _storage.read(key: key)),
      );
      if (previous.every((value) => value != null)) {
        candidate = _Session(previous[0]!, previous[1]!, previous[2]!, null);
      }
    }
    if (version != _sessionVersion) return false;
    if (candidate == null ||
        candidate.access.isEmpty ||
        candidate.refresh.isEmpty) {
      return false;
    }
    if (stored == null) {
      await _saveSession(candidate);
      await _queueStorage(_deleteLegacySession);
    }
    if (version != _sessionVersion) return false;
    _session = candidate;
    return true;
  }

  Future<void> _clearSession() {
    _sessionVersion++;
    _session = null;
    _legacyAccountId = null;
    _refreshing = null;
    final cleared = _queueStorage(() async {
      await _deleteLegacySession();
      await _storage.delete(key: _sessionKey);
    });
    notifyListeners();
    return cleared;
  }

  Uri _url(String path) {
    final uri = Uri.parse(_baseUrl);
    if (kReleaseMode && uri.scheme != 'https') {
      throw const ApiError('The release app needs an HTTPS server URL.');
    }
    return uri.resolve(path);
  }

  Future<http.Response> _credentialRequest(
    String path,
    Map<String, String> body,
  ) => _client
      .post(
        _url(path),
        headers: {
          'Accept': 'application/json',
          'Content-Type': 'application/json',
        },
        body: jsonEncode(body),
      )
      .timeout(_timeout);

  Future<void> _refreshAccess(int version) async {
    final current = _refreshing;
    if (current != null) {
      await current;
      return;
    }
    final refresh = _performRefresh(version);
    _refreshing = refresh;
    try {
      await refresh;
    } finally {
      if (identical(_refreshing, refresh)) _refreshing = null;
    }
  }

  Future<void> _performRefresh(int version) async {
    final session = _session;
    if (session == null || version != _sessionVersion) {
      throw const SessionExpired();
    }
    final response = await _credentialRequest('auth/refresh/', {
      'refresh': session.refresh,
    });
    if (version != _sessionVersion) {
      if (response.statusCode == 200) {
        final rotated = _read(response)['refresh'];
        if (rotated is String) unawaited(_revoke(rotated));
      }
      throw const SessionExpired();
    }
    if (response.statusCode == 401) {
      await _clearSession();
      throw const SessionExpired();
    }
    final result = _read(response);
    final next = _Session(
      result['access'] as String,
      result['refresh'] as String,
      session.role,
      session.userId,
    );
    await _saveSession(next);
    if (version != _sessionVersion) {
      unawaited(_revoke(next.refresh));
      throw const SessionExpired();
    }
    _session = next;
  }

  Future<http.Response> _authenticated(
    Future<http.Response> Function(String token, int version) send,
  ) async {
    final version = _sessionVersion;
    final initialToken = _session?.access;
    if (initialToken == null) throw const SessionExpired();
    var response = await send(initialToken, version);
    if (version != _sessionVersion) throw const SessionExpired();
    if (response.statusCode != 401) return response;

    // This attempt was rejected before the action ran.
    if (_session?.access == initialToken) await _refreshAccess(version);
    final retryToken = _session?.access;
    if (retryToken == null || version != _sessionVersion) {
      throw const SessionExpired();
    }
    response = await send(retryToken, version);
    if (version != _sessionVersion) throw const SessionExpired();
    if (response.statusCode == 401 && _session?.access == retryToken) {
      await _clearSession();
      throw const SessionExpired();
    }
    return response;
  }

  Future<http.Response> _send(
    http.BaseRequest request,
    String token,
    int version,
  ) {
    if (version != _sessionVersion) throw const SessionExpired();
    request.headers['Accept'] = 'application/json';
    request.headers['Authorization'] = 'Bearer $token';
    return _client
        .send(request)
        .then(http.Response.fromStream)
        .timeout(_timeout);
  }

  Future<http.Response> _request(
    String method,
    String path, {
    Object? body,
    Map<String, String>? query,
  }) => _authenticated((token, version) {
    final url = query == null
        ? _url(path)
        : _url(path).replace(queryParameters: query);
    final request = http.Request(method, url);
    if (body != null) {
      request.headers['Content-Type'] = 'application/json';
      request.body = jsonEncode(body);
    }
    return _send(request, token, version);
  });

  Object? _decode(http.Response response) {
    if (response.statusCode == 204) return <String, dynamic>{};
    final Object? decoded;
    try {
      decoded = jsonDecode(response.body);
    } on FormatException {
      throw ApiError(
        'The server returned an unexpected response.',
        response.statusCode,
      );
    }
    if (response.statusCode >= 400) {
      if (decoded is! Map<String, dynamic>) {
        throw ApiError(
          'Fixora could not complete the request.',
          response.statusCode,
        );
      }
      final detail = decoded['detail'];
      final message = detail is String
          ? detail
          : decoded.entries
                .map((entry) {
                  final value = entry.value;
                  return '${entry.key}: ${value is List ? value.join(' ') : value}';
                })
                .join('\n');
      throw ApiError(message, response.statusCode);
    }
    return decoded;
  }

  Map<String, dynamic> _read(http.Response response) {
    final decoded = _decode(response);
    if (decoded is! Map<String, dynamic>) {
      throw ApiError(
        'The server returned an unexpected response.',
        response.statusCode,
      );
    }
    return decoded;
  }

  List<dynamic> _readList(http.Response response) {
    final decoded = _decode(response);
    if (decoded is! List) {
      throw ApiError(
        'The server returned an unexpected response.',
        response.statusCode,
      );
    }
    return decoded;
  }

  Future<String> register({
    required String username,
    required String displayName,
    required String password,
  }) async {
    final result = _read(
      await _credentialRequest('auth/register/', {
        'username': username,
        'display_name': displayName,
        'password': password,
      }),
    );
    final registeredUsername = result['username'];
    if (registeredUsername is! String) {
      throw const ApiError('Fixora could not confirm the new account.');
    }
    return registeredUsername;
  }

  Future<void> signIn(String username, String password) async {
    final version = ++_sessionVersion;
    final result = _read(
      await _credentialRequest('auth/login/', {
        'username': username,
        'password': password,
      }),
    );
    final profile = result['profile'] as Map<String, dynamic>;
    final session = _Session(
      result['access'] as String,
      result['refresh'] as String,
      profile['role'] as String,
      profile['id'] as int,
    );
    if (version != _sessionVersion) {
      unawaited(_revoke(session.refresh));
      return;
    }
    await _saveSession(session);
    if (version == _sessionVersion) {
      _session = session;
    } else {
      unawaited(_revoke(session.refresh));
    }
  }

  Future<void> _revoke(String token) async {
    try {
      await _credentialRequest('auth/logout/', {'refresh': token});
    } on Exception {
      // Deleting the local session does not depend on server connectivity.
    }
  }

  Future<void> signOut() async {
    final token = _session?.refresh;
    try {
      await _clearSession();
    } finally {
      if (token != null) unawaited(_revoke(token));
    }
  }

  Future<List<ReferenceOption>> references(String path) async {
    final version = _sessionVersion;
    final options = <ReferenceOption>[];
    for (var page = 1; ; page++) {
      final response = await _request(
        'GET',
        path,
        query: {'page': '$page', 'page_size': '100'},
      );
      if (version != _sessionVersion) throw const SessionExpired();
      final result = _read(response);
      options.addAll(
        (result['results'] as List).map(
          (entry) => ReferenceOption.fromJson(entry as Map<String, dynamic>),
        ),
      );
      if (result['next'] == null) return options;
    }
  }

  Future<int> _accountId() async {
    final version = _sessionVersion;
    final id =
        _session?.userId ?? _legacyAccountId ?? (await profile())['id'] as int;
    if (version != _sessionVersion) throw const SessionExpired();
    _legacyAccountId = id;
    return id;
  }

  Future<String> _pendingStorageKey() async =>
      'fixora.pending_submission.${await _accountId()}';

  static const _photoTargetKey = 'fixora.photo_picker_target';

  Future<void> rememberPhotoTarget(int? task) async {
    final version = _sessionVersion;
    final account = await _accountId();
    await _queueStorage(() async {
      if (version != _sessionVersion) throw const SessionExpired();
      await _storage.write(
        key: _photoTargetKey,
        value: jsonEncode({'account': account, 'task': task}),
      );
    });
    if (version != _sessionVersion) throw const SessionExpired();
  }

  Future<({int? task})?> takePhotoTarget() async {
    final version = _sessionVersion;
    final account = await _accountId();
    ({int? task})? target;
    await _queueStorage(() async {
      if (version != _sessionVersion) throw const SessionExpired();
      final stored = await _storage.read(key: _photoTargetKey);
      if (stored == null) return;
      final data = jsonDecode(stored) as Map<String, dynamic>;
      if (data['account'] != account) return;
      target = (task: data['task'] as int?);
      await _storage.delete(key: _photoTargetKey);
    });
    if (version != _sessionVersion) throw const SessionExpired();
    return target;
  }

  Future<File> _draftPhoto(int account, String photoId) async {
    final folder = await _draftDirectory();
    await folder.create(recursive: true);
    return File(
      '${folder.path}${Platform.pathSeparator}fixora-draft-$account-$photoId',
    );
  }

  String _draftKey(int account, bool submission) => submission
      ? 'fixora.submission_payload.$account'
      : 'fixora.draft.$account';

  Future<RequestDraft?> loadDraft({bool submission = false}) async {
    final version = _sessionVersion;
    final account = await _accountId();
    final raw = await _storage.read(key: _draftKey(account, submission));
    if (raw == null) return null;
    final data = jsonDecode(raw) as Map<String, dynamic>;
    final photoId = data['photoId'] as String?;
    final photo = photoId == null ? null : await _draftPhoto(account, photoId);
    final hasPhoto = photo != null && await photo.exists();
    if (version != _sessionVersion) throw const SessionExpired();
    return (
      building: data['building'] as int?,
      room: data['room'] as int?,
      category: data['category'] as int?,
      description: data['description'] as String,
      photo: hasPhoto ? XFile(photo.path) : null,
    );
  }

  Future<void> saveDraft(RequestDraft? draft, {bool submission = false}) async {
    final version = _sessionVersion;
    final account = await _accountId();
    final key = _draftKey(account, submission);
    await _queueStorage(() async {
      if (version != _sessionVersion) throw const SessionExpired();
      final previous = await _storage.read(key: key);
      final oldPhotoId = previous == null
          ? null
          : (jsonDecode(previous) as Map<String, dynamic>)['photoId']
                as String?;
      if (draft == null) {
        if (previous != null) await _storage.delete(key: key);
      } else {
        final image = draft.photo;
        final extension = image == null
            ? ''
            : RegExp(r'\.[a-zA-Z0-9]{1,8}$').stringMatch(image.name) ?? '';
        final photoId = image == null ? null : '${newOperationKey()}$extension';
        final photo = photoId == null
            ? null
            : await _draftPhoto(account, photoId);
        try {
          if (photo != null) await image!.saveTo(photo.path);
          await _storage.write(
            key: key,
            value: jsonEncode({
              'building': draft.building,
              'room': draft.room,
              'category': draft.category,
              'description': draft.description,
              'photoId': photoId,
            }),
          );
        } on Exception {
          if (photo != null) await _deleteDraftPhoto(photo);
          rethrow;
        }
      }
      if (oldPhotoId != null) {
        await _deleteDraftPhoto(await _draftPhoto(account, oldPhotoId));
      }
    });
    if (version != _sessionVersion) throw const SessionExpired();
  }

  Future<void> _deleteDraftPhoto(File photo) async {
    try {
      if (await photo.exists()) await photo.delete();
    } on FileSystemException {
      // The active draft no longer references this file.
    }
  }

  Future<String?> pendingSubmission() async {
    final version = _sessionVersion;
    final key = await _pendingStorageKey();
    final value = await _storage.read(key: key);
    if (version != _sessionVersion) throw const SessionExpired();
    return value;
  }

  static String newOperationKey() {
    final random = Random.secure();
    final bytes = List.generate(16, (_) => random.nextInt(256));
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    final hex = bytes
        .map((byte) => byte.toRadixString(16).padLeft(2, '0'))
        .join();
    return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
        '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
  }

  Future<String> rememberSubmission() async {
    final version = _sessionVersion;
    final storageKey = await _pendingStorageKey();
    final key = newOperationKey();
    await _queueStorage(() => _storage.write(key: storageKey, value: key));
    if (version != _sessionVersion) throw const SessionExpired();
    return key;
  }

  Future<void> forgetSubmission(String key) async {
    final storageKey = await _pendingStorageKey();
    await _queueStorage(() async {
      if (await _storage.read(key: storageKey) == key) {
        await _storage.delete(key: storageKey);
      }
    });
  }

  Future<String?> submissionReference(String key) async {
    final result = _read(
      await _request('GET', 'requests/submission/', query: {'key': key}),
    );
    if (!result.containsKey('reference')) {
      throw const ApiError('Fixora could not check the submission.');
    }
    return result['reference'] as String?;
  }

  Future<String> submit({
    required int room,
    required int category,
    required String description,
    required XFile photo,
    required String submissionKey,
  }) async {
    if (await photo.length() > 5 * 1024 * 1024) {
      throw const ApiError('Choose a photo no larger than 5 MB.', 400);
    }
    try {
      final response = await _authenticated((token, version) async {
        final request = http.MultipartRequest('POST', _url('requests/'))
          ..headers['Idempotency-Key'] = submissionKey
          ..fields.addAll({
            'room': '$room',
            'category': '$category',
            'description': description,
          })
          ..files.add(
            await http.MultipartFile.fromPath(
              'photo',
              photo.path,
              filename: photo.name,
            ),
          );
        return _send(request, token, version);
      });
      if (response.statusCode >= 500) throw const SubmissionUnconfirmed();
      final reference = _read(response)['reference'];
      if (reference is! String) throw const SubmissionUnconfirmed();
      return reference;
    } on TimeoutException {
      throw const SubmissionUnconfirmed();
    } on http.ClientException {
      throw const SubmissionUnconfirmed();
    } on ApiError catch (error) {
      final status = error.status;
      if (status != null && status >= 200 && status < 300) {
        throw const SubmissionUnconfirmed();
      }
      rethrow;
    }
  }

  Future<ResultPage<RequestSummary>> requests({int page = 1}) =>
      _listPage('requests/', page, RequestSummary.fromJson);

  Future<ResultPage<T>> _listPage<T>(
    String path,
    int page,
    T Function(Map<String, dynamic>) parse,
  ) async {
    final result = _read(await _request('GET', path, query: {'page': '$page'}));
    final next = result['next'] as String?;
    final nextPage = next == null
        ? null
        : int.tryParse(Uri.tryParse(next)?.queryParameters['page'] ?? '');
    return (
      items: (result['results'] as List)
          .cast<Map<String, dynamic>>()
          .map(parse)
          .toList(),
      total: result['count'] as int?,
      nextPage: nextPage != null && nextPage > page ? nextPage : null,
    );
  }

  Future<RequestSummary> request(int id) async =>
      RequestSummary.fromJson(_read(await _request('GET', 'requests/$id/')));

  Future<void> updateRequest(int id, {required String description}) async {
    _read(
      await _request(
        'PATCH',
        'requests/$id/',
        body: {'description': description},
      ),
    );
  }

  Future<List<dynamic>> history(int id) async =>
      _readList(await _request('GET', 'requests/$id/history/'));

  Future<List<AttachmentItem>> attachments(int id) async =>
      _readList(await _request('GET', 'requests/$id/attachments/'))
          .map((item) => AttachmentItem.fromJson(item as Map<String, dynamic>))
          .toList();

  Future<Uint8List> attachmentContent(
    int requestId,
    int attachmentId, {
    bool preview = false,
  }) async {
    final response = await _request(
      'GET',
      'requests/$requestId/attachments/$attachmentId/${preview ? 'preview' : 'content'}/',
    );
    if (response.statusCode >= 400) _read(response);
    return response.bodyBytes;
  }

  Future<void> acknowledge(int id) async {
    _read(await _request('POST', 'requests/$id/acknowledge/'));
  }

  Future<RequestSummary> startRequest(int id) async => RequestSummary.fromJson(
    _read(await _request('POST', 'requests/$id/start/')),
  );

  Future<void> addProgress(int id, String note, String operationKey) async {
    _read(
      await _request(
        'POST',
        'requests/$id/updates/',
        body: {'note': note, 'operation_key': operationKey},
      ),
    );
  }

  Future<RequestSummary> completeRequest(
    int id,
    String note,
    XFile photo,
  ) async {
    if (await photo.length() > 5 * 1024 * 1024) {
      throw const ApiError('Choose a photo no larger than 5 MB.', 400);
    }
    return RequestSummary.fromJson(
      _read(
        await _authenticated((token, version) async {
          final request =
              http.MultipartRequest('POST', _url('requests/$id/complete/'))
                ..fields['note'] = note
                ..files.add(
                  await http.MultipartFile.fromPath('photo', photo.path),
                );
          return _send(request, token, version);
        }),
      ),
    );
  }

  Future<ResultPage<NotificationItem>> notifications({int page = 1}) =>
      _listPage('notifications/', page, NotificationItem.fromJson);

  Future<NotificationItem> markNotificationRead(int id) async =>
      NotificationItem.fromJson(
        _read(await _request('POST', 'notifications/$id/read/')),
      );

  Future<Map<String, dynamic>> profile() async =>
      _read(await _request('GET', 'me/'));

  Future<void> updateProfile(String displayName) async {
    _read(await _request('PATCH', 'me/', body: {'display_name': displayName}));
  }

  @override
  void dispose() {
    _sessionVersion++;
    _client.close();
    super.dispose();
  }
}
