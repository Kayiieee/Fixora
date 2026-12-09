import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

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
  const RequestSummary({required this.id, required this.reference, required this.status, required this.description, required this.priority, required this.roomName, required this.categoryName});
  factory RequestSummary.fromJson(Map<String, dynamic> json) => RequestSummary(id: json['id'] as int, reference: json['reference'] as String, status: json['status'] as String, description: json['description'] as String, priority: json['priority'] as String? ?? 'normal', roomName: json['room_name'] as String? ?? 'Room unavailable', categoryName: json['category_name'] as String? ?? 'Category unavailable');
  final int id;
  final String reference;
  final String status;
  final String description;
  final String priority;
  final String roomName;
  final String categoryName;
}

class NotificationItem {
  const NotificationItem({required this.id, required this.kind, required this.reference, required this.read});
  factory NotificationItem.fromJson(Map<String, dynamic> json) => NotificationItem(id: json['id'] as int, kind: json['kind'] as String, reference: json['reference'] as String, read: json['read_at'] != null);
  final int id;
  final String kind;
  final String reference;
  final bool read;
}

class AttachmentItem {
  const AttachmentItem({required this.id, required this.purpose, required this.createdAt});
  factory AttachmentItem.fromJson(Map<String, dynamic> json) => AttachmentItem(
    id: json['id'] as int,
    purpose: json['purpose'] as String,
    createdAt: json['created_at'] as String,
  );
  final int id;
  final String purpose;
  final String createdAt;
}

class FixoraApi {
  static const _baseUrl = String.fromEnvironment(
    'FIXORA_API_URL',
    defaultValue: 'http://10.0.2.2:8000/api/v1/',
  );
  static const _timeout = Duration(seconds: 20);

  String? _access;
  String? _refresh;
  String? _role;
  Future<bool>? _refreshing;
  static const _storage = FlutterSecureStorage();

  String? get role => _role;
  bool get signedIn => _access != null;

  Future<bool> restoreSession() async {
    _access = await _storage.read(key: 'fixora.access');
    _refresh = await _storage.read(key: 'fixora.refresh');
    _role = await _storage.read(key: 'fixora.role');
    if (_access == null || _refresh == null || _role == null) {
      await clearSession();
      return false;
    }
    return true;
  }

  Future<void> clearSession() async {
    _access = _refresh = _role = null;
    await _storage.deleteAll();
  }

  Uri _url(String path) {
    final uri = Uri.parse(_baseUrl);
    if (kReleaseMode && uri.scheme != 'https') {
      throw const ApiError('The release app needs an HTTPS server URL.');
    }
    return uri.resolve(path);
  }

  Map<String, String> get _headers => {
    'Accept': 'application/json',
    if (_access case final token?) 'Authorization': 'Bearer $token',
  };

  Future<bool> _refreshAccessToken() {
    final active = _refreshing;
    if (active != null) return active;
    final operation = _performRefresh();
    _refreshing = operation;
    operation.whenComplete(() => _refreshing = null);
    return operation;
  }

  Future<bool> _performRefresh() async {
    final token = _refresh;
    if (token == null) return false;
    try {
      final response = await http
          .post(
            _url('auth/refresh/'),
            headers: {'Content-Type': 'application/json', 'Accept': 'application/json'},
            body: jsonEncode({'refresh': token}),
          )
          .timeout(_timeout);
      final result = _read(response);
      _access = result['access'] as String;
      _refresh = result['refresh'] as String;
      await _storage.write(key: 'fixora.access', value: _access);
      await _storage.write(key: 'fixora.refresh', value: _refresh);
      return true;
    } on Exception {
      await clearSession();
      return false;
    }
  }

  Map<String, dynamic> _read(http.Response response) {
    if (response.statusCode == 204) return {};
    final Object? json;
    try {
      json = jsonDecode(response.body);
    } on FormatException {
      throw const ApiError('The server returned an unexpected response.');
    }
    if (json is! Map<String, dynamic>) {
      throw const ApiError('The server returned an unexpected response.');
    }
    if (response.statusCode >= 400) {
      final message = json['detail'];
      throw ApiError(
        message is String
            ? message
            : json.entries
                  .map(
                    (item) =>
                        '${item.key}: ${item.value is List ? (item.value as List).join(' ') : item.value}',
                  )
                  .join('\n'),
        response.statusCode,
      );
    }
    return json;
  }

  Future<void> signIn(String username, String password) async {
    final response = await http
        .post(
          _url('auth/login/'),
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'username': username, 'password': password}),
        )
        .timeout(_timeout);
    final result = _read(response);
    _role = (result['profile'] as Map)['role'] as String?;
    if (_role == null) {
      await _revoke(result['refresh'] as String);
      throw const ApiError('The server did not return a valid account role.');
    }
    _access = result['access'] as String;
    _refresh = result['refresh'] as String;
    await _storage.write(key: 'fixora.access', value: _access);
    await _storage.write(key: 'fixora.refresh', value: _refresh);
    await _storage.write(key: 'fixora.role', value: _role);
  }

  Future<void> _revoke(String token) async {
    final response = await http
        .post(
          _url('auth/logout/'),
          headers: {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
          },
          body: jsonEncode({'refresh': token}),
        )
        .timeout(_timeout);
    _read(response);
  }

  Future<void> signOut() async {
    final token = _refresh;
    await clearSession();
    if (token != null) await _revoke(token);
  }

  Future<List<ReferenceOption>> references(String path) async {
    return _references(path, allowRefresh: true);
  }

  Future<List<ReferenceOption>> _references(String path, {required bool allowRefresh}) async {
    var page = 1;
    final options = <ReferenceOption>[];
    while (true) {
      final response = await http
          .get(
            _url(
              path,
            ).replace(queryParameters: {'page': '$page', 'page_size': '100'}),
            headers: _headers,
          )
          .timeout(_timeout);
      late Map<String, dynamic> result;
      try {
        result = _read(response);
      } on ApiError catch (error) {
        if (allowRefresh && error.status == 401 && await _refreshAccessToken()) {
          return _references(path, allowRefresh: false);
        }
        rethrow;
      }
      options.addAll(
        (result['results'] as List).map(
          (entry) => ReferenceOption.fromJson(entry as Map<String, dynamic>),
        ),
      );
      if (result['next'] == null) return options;
      page++;
    }
  }

  Future<String> submit({
    required int room,
    required int category,
    required String description,
    required XFile photo,
  }) async {
    if (await photo.length() > 5 * 1024 * 1024) {
      throw const ApiError('Choose a photo no larger than 5 MB.');
    }
    final request = http.MultipartRequest('POST', _url('requests/'))
      ..headers.addAll(_headers)
      ..fields.addAll({
        'room': '$room',
        'category': '$category',
        'description': description,
      })
      ..files.add(await http.MultipartFile.fromPath('photo', photo.path));
    final response = await request
        .send()
        .then(http.Response.fromStream)
        .timeout(_timeout);
    return _read(response)['reference'] as String;
  }

  Future<List<RequestSummary>> requests() async {
    final result = _read(await http.get(_url('requests/'), headers: _headers).timeout(_timeout));
    return (result['results'] as List).map((item) => RequestSummary.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<void> updateRequest(int id, {required String description}) async {
    final response = await http.patch(
      _url('requests/$id/'),
      headers: {..._headers, 'Content-Type': 'application/json'},
      body: jsonEncode({'description': description}),
    ).timeout(_timeout);
    _read(response);
  }

  Future<List<dynamic>> history(int id) async {
    final response = await http
        .get(_url('requests/$id/history/'), headers: _headers)
        .timeout(_timeout);
    if (response.statusCode >= 400) {
      _read(response);
    }
    final decoded = jsonDecode(response.body);
    if (decoded is! List) {
      throw const ApiError('The server returned an unexpected timeline.');
    }
    return decoded;
  }

  Future<List<AttachmentItem>> attachments(int id) async {
    final response = await http.get(_url('requests/$id/attachments/'), headers: _headers).timeout(_timeout);
    if (response.statusCode >= 400) {
      _read(response);
    }
    final result = jsonDecode(response.body);
    if (result is! List) {
      throw const ApiError('The server returned unexpected evidence data.');
    }
    return result
        .map((item) => AttachmentItem.fromJson(item as Map<String, dynamic>))
        .toList();
  }

  Future<Uint8List> attachmentContent(int requestId, int attachmentId) async {
    final response = await http.get(
      _url('requests/$requestId/attachments/$attachmentId/content/'),
      headers: _headers,
    ).timeout(_timeout);
    if (response.statusCode >= 400) {
      _read(response);
    }
    return response.bodyBytes;
  }

  Future<void> acknowledge(int id) async { _read(await http.post(_url('requests/$id/acknowledge/'), headers: _headers).timeout(_timeout)); }

  Future<void> startRequest(int id) async { _read(await http.post(_url('requests/$id/start/'), headers: _headers).timeout(_timeout)); }

  Future<void> addProgress(int id, String note) async {
    _read(await http.post(_url('requests/$id/updates/'), headers: {..._headers, 'Content-Type': 'application/json'}, body: jsonEncode({'note': note})).timeout(_timeout));
  }

  Future<void> completeRequest(int id, String note, XFile photo) async {
    final request = http.MultipartRequest('POST', _url('requests/$id/complete/'))
      ..headers.addAll(_headers)
      ..fields['note'] = note
      ..files.add(await http.MultipartFile.fromPath('photo', photo.path));
    _read(await request.send().then(http.Response.fromStream).timeout(_timeout));
  }

  Future<List<NotificationItem>> notifications() async {
    final result = _read(await http.get(_url('notifications/'), headers: _headers).timeout(_timeout));
    return (result['results'] as List).map((item) => NotificationItem.fromJson(item as Map<String, dynamic>)).toList();
  }

  Future<void> markNotificationRead(int id) async { _read(await http.post(_url('notifications/$id/read/'), headers: _headers).timeout(_timeout)); }

  Future<Map<String, dynamic>> profile() async => _read(await http.get(_url('me/'), headers: _headers).timeout(_timeout));

  Future<void> updateProfile(String displayName) async {
    final response = await http.patch(
      _url('me/'),
      headers: {..._headers, 'Content-Type': 'application/json'},
      body: jsonEncode({'display_name': displayName}),
    ).timeout(_timeout);
    _read(response);
  }
}
