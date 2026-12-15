import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:http/http.dart' as http;
import 'package:image_picker/image_picker.dart';

import 'fixora_api.dart';

void main() => runApp(const FixoraApp());

class FixoraApp extends StatelessWidget {
  const FixoraApp({super.key, this.api});
  final FixoraApi? api;
  @override
  Widget build(BuildContext context) {
    final scheme = ColorScheme.fromSeed(seedColor: const Color(0xFF087F78));
    return MaterialApp(
      title: 'Fixora',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: scheme,
        scaffoldBackgroundColor: const Color(0xFFF6F8F8),
        appBarTheme: const AppBarTheme(
          backgroundColor: Color(0xFFF6F8F8),
          elevation: 0,
        ),
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 16,
            vertical: 16,
          ),
          border: OutlineInputBorder(borderRadius: BorderRadius.circular(16)),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: Color(0xFFDDE5E4)),
          ),
        ),
        cardTheme: CardThemeData(
          elevation: 0,
          color: Colors.white,
          margin: EdgeInsets.zero,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(24),
          ),
        ),
      ),
      home: RequestScreen(api: api),
    );
  }
}

enum _Section { references, rooms, requests, notifications, submission, draft }

enum _AccountPage { welcome, login, register }

class RequestScreen extends StatefulWidget {
  const RequestScreen({super.key, this.api});
  final FixoraApi? api;
  @override
  State<RequestScreen> createState() => _RequestScreenState();
}

class _RequestScreenState extends State<RequestScreen> {
  late final _api = widget.api ?? FixoraApi();
  final _loginForm = GlobalKey<FormState>();
  final _requestForm = GlobalKey<FormState>();
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _displayName = TextEditingController();
  final _confirmPassword = TextEditingController();
  _AccountPage _accountPage = _AccountPage.welcome;
  bool _showPassword = false;
  String? _accountNotice;
  final _description = TextEditingController();
  final _workNote = TextEditingController();
  bool _signedIn = false;
  bool _restoring = true;
  bool _signingOut = false;
  bool _busy = false;
  int _tab = 0;
  String? _error;
  String? _submissionKey;
  RequestDraft? _submissionPayload;
  bool _submissionReady = false;
  bool _retrySubmission = false;
  bool _lockSubmissionFields = false;
  bool _hasDraft = false;
  final _loads = <_Section, Object>{};
  final _loadErrors = <_Section, String>{};
  int? _building;
  int? _room;
  int? _category;
  XFile? _photo;
  XFile? _completionPhoto;
  XFile? _recoveredRequestPhoto;
  final _recoveredTaskPhotos = <int, XFile>{};
  final _pendingProgress = <int, ({String key, String note})>{};
  RequestSummary? _selectedTask;
  List<ReferenceOption> _buildings = [];
  List<ReferenceOption> _rooms = [];
  List<ReferenceOption> _categories = [];
  List<RequestSummary> _requests = [];
  List<NotificationItem> _notifications = [];
  int? _nextRequests;
  int? _nextNotifications;
  int? _requestCount;

  bool get _progressUnconfirmed =>
      _pendingProgress.containsKey(_selectedTask?.id);

  @override
  void initState() {
    super.initState();
    _api.addListener(_sessionChanged);
    unawaited(_restore());
  }

  @override
  void dispose() {
    _api.removeListener(_sessionChanged);
    if (widget.api == null) _api.dispose();
    _username.dispose();
    _password.dispose();
    _displayName.dispose();
    _confirmPassword.dispose();
    _description.dispose();
    _workNote.dispose();
    super.dispose();
  }

  Future<void> _restore() async {
    try {
      if (await _api.restoreSession() && mounted) {
        setState(() {
          _signedIn = true;
          _tab = _api.role == 'requester' ? 1 : 0;
        });
        await _recoverPhoto();
        unawaited(_loadForRole());
      }
    } on Exception {
      if (mounted) {
        setState(
          () => _error = 'Could not restore the session. Sign in again.',
        );
      }
    } finally {
      if (mounted) setState(() => _restoring = false);
    }
  }

  void _sessionChanged() {
    if (!mounted || !_signedIn || _api.signedIn) return;
    Navigator.of(context).popUntil((route) => route.isFirst);
    PaintingBinding.instance.imageCache.clear();
    PaintingBinding.instance.imageCache.clearLiveImages();
    setState(() {
      _signedIn = false;
      _accountPage = _AccountPage.login;
      _accountNotice = null;
      _showPassword = false;
      _tab = 0;
      _error = _signingOut ? null : const SessionExpired().message;
      _submissionKey = null;
      _submissionPayload = null;
      _submissionReady = _retrySubmission = _lockSubmissionFields = false;
      _hasDraft = false;
      _building = _room = _category = null;
      _photo = _completionPhoto = null;
      _recoveredRequestPhoto = null;
      _recoveredTaskPhotos.clear();
      _pendingProgress.clear();
      _selectedTask = null;
      _buildings = _rooms = _categories = [];
      _requests = [];
      _notifications = [];
      _nextRequests = _nextNotifications = _requestCount = null;
      _loads.clear();
      _loadErrors.clear();
      _username.clear();
      _password.clear();
      _displayName.clear();
      _confirmPassword.clear();
      _description.clear();
      _workNote.clear();
    });
  }

  Future<void> _loadForRole() => Future.wait([
    if (_api.role == 'requester') ...[
      _loadReferences(),
      _loadPendingSubmission(),
      _loadDraft(),
    ],
    if (_api.role == 'requester' || _api.role == 'technician') _loadInbox(),
  ]);

  Future<void> _loadInbox() =>
      Future.wait([_loadRequests(), _loadNotifications()]);

  Future<void> _loadSection<T>(
    _Section section,
    Future<T> Function() fetch,
    void Function(T) apply,
  ) async {
    if (!mounted || !_api.signedIn) return;
    if (_loads.containsKey(section) && section != _Section.rooms) return;
    final operation = Object();
    final session = _api.sessionVersion;
    bool isCurrent() =>
        mounted &&
        session == _api.sessionVersion &&
        _loads[section] == operation;
    setState(() {
      _loads[section] = operation;
      _loadErrors.remove(section);
    });
    try {
      final value = await fetch();
      if (isCurrent()) setState(() => apply(value));
    } on Exception catch (error) {
      if (isCurrent()) setState(() => _loadErrors[section] = _message(error));
    } finally {
      if (isCurrent()) setState(() => _loads.remove(section));
    }
  }

  void _applyRequests(List<RequestSummary> requests) {
    _requests = requests;
    final selected = _selectedTask;
    if (selected != null) {
      for (final item in requests) {
        if (item.id == selected.id) {
          _selectedTask = item;
          return;
        }
      }
      _selectedTask = null;
      _workNote.clear();
      _completionPhoto = null;
    }
  }

  Future<void> _loadRequests({int page = 1}) => _loadSection(
    _Section.requests,
    () => _api.requests(page: page),
    (result) {
      _nextRequests = result.nextPage;
      _requestCount = result.total;
      _applyRequests(
        page == 1
            ? result.items
            : [
                ...{
                  for (final item in [..._requests, ...result.items])
                    item.id: item,
                }.values,
              ],
      );
    },
  );

  Future<void> _loadNotifications({int page = 1}) => _loadSection(
    _Section.notifications,
    () => _api.notifications(page: page),
    (result) {
      _nextNotifications = result.nextPage;
      _notifications = page == 1
          ? result.items
          : [
              ...{
                for (final item in [..._notifications, ...result.items])
                  item.id: item,
              }.values,
            ];
    },
  );

  Future<void> _markRead(int id) => _perform(() => _setNotificationRead(id));

  Future<void> _setNotificationRead(int id) async {
    final item = await _api.markNotificationRead(id);
    if (!mounted) return;
    setState(
      () => _notifications = [
        for (final current in _notifications) current.id == id ? item : current,
      ],
    );
  }

  Future<void> _openUpdate(NotificationItem notification) => _perform(() async {
    final id = notification.requestId;
    final request = id == null ? null : await _api.request(id);
    if (!notification.read) await _setNotificationRead(notification.id);
    if (mounted && request != null) unawaited(_showRequest(context, request));
  });

  Widget _loadMore(_Section section) {
    final requests = section == _Section.requests;
    final page = requests ? _nextRequests : _nextNotifications;
    if (page == null) return const SizedBox.shrink();
    Future<void> load() =>
        requests ? _loadRequests(page: page) : _loadNotifications(page: page);
    return OutlinedButton(
      onPressed: _loads.containsKey(section) ? null : load,
      child: Text(requests ? 'Load more requests' : 'Load more notifications'),
    );
  }

  Future<void> _loadPendingSubmission() async {
    int? building;
    await _loadSection(
      _Section.submission,
      () async {
        final key = await _api.pendingSubmission();
        final draft = key == null
            ? null
            : await _api.loadDraft(submission: true);
        return (key, draft);
      },
      (result) {
        final (key, draft) = result;
        _submissionKey = key;
        _submissionReady = true;
        if (draft != null) {
          _showDraft(draft);
          building = draft.building;
          if (draft.photo != null &&
              draft.room != null &&
              draft.category != null) {
            _submissionPayload = draft;
            _lockSubmissionFields = true;
          }
        }
      },
    );
    if (building != null && building == _building) await _loadRooms(building!);
  }

  void _showDraft(RequestDraft draft) {
    _building = draft.building;
    _room = draft.room;
    _category = draft.category;
    _description.text = draft.description;
    _photo = draft.photo;
  }

  Future<void> _loadDraft() async {
    int? building;
    await _loadSection(_Section.draft, _api.loadDraft, (draft) {
      if (draft == null) return;
      _hasDraft = true;
      if (_submissionPayload != null) return;
      _showDraft(draft);
      building = draft.building;
      _photo = _recoveredRequestPhoto ?? draft.photo;
    });
    _recoveredRequestPhoto = null;
    if (building != null && building == _building) await _loadRooms(building!);
  }

  RequestDraft get _currentDraft => (
    building: _building,
    room: _room,
    category: _category,
    description: _description.text,
    photo: _photo,
  );

  Future<void> _saveDraft() async {
    await _api.saveDraft(_currentDraft);
    final saved = await _api.loadDraft();
    if (!mounted || !_signedIn) return;
    setState(() {
      _hasDraft = true;
      _photo = saved?.photo;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Draft saved on this device.')),
    );
  }

  Future<void> _discardDraft() async {
    await _api.saveDraft(null);
    if (!mounted || !_signedIn) return;
    setState(() {
      _hasDraft = false;
      _description.clear();
      _building = _room = _category = null;
      _rooms = [];
      _photo = null;
      _loads.remove(_Section.rooms);
      _loadErrors.remove(_Section.rooms);
    });
  }

  String _message(Exception error) => switch (error) {
    ApiError() => error.message,
    TimeoutException() =>
      'Fixora took too long to respond. Check your connection and try again.',
    PlatformException() =>
      'Fixora could not complete this action on your device.',
    _ => 'Could not connect to Fixora. Check your connection and try again.',
  };

  Future<void> _signOut() async {
    _signingOut = true;
    try {
      await _api.signOut();
    } finally {
      _signingOut = false;
    }
  }

  Future<void> _perform(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } on SessionExpired {
      // Session changes reset the account screen and close its dialogs.
    } on Exception catch (error) {
      if (mounted) setState(() => _error = _message(error));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signIn() => _perform(() async {
    if (!_loginForm.currentState!.validate()) return;
    await _api.signIn(_username.text.trim(), _password.text);
    if (!mounted || !_api.signedIn) return;
    _password.clear();
    setState(() {
      _signedIn = true;
      _tab = _api.role == 'requester' ? 1 : 0;
    });
    unawaited(_loadForRole());
  });

  void _openAccountPage(_AccountPage page) {
    FocusScope.of(context).unfocus();
    setState(() {
      _accountPage = page;
      _password.clear();
      _confirmPassword.clear();
      _showPassword = false;
      _error = _accountNotice = null;
    });
  }

  Future<void> _register() => _perform(() async {
    if (!_loginForm.currentState!.validate()) return;
    final username = await _api.register(
      username: _username.text.trim(),
      displayName: _displayName.text.trim(),
      password: _password.text,
    );
    if (!mounted) return;
    _openAccountPage(_AccountPage.login);
    setState(() {
      _username.text = username;
      _displayName.clear();
      _accountNotice = 'Your account is ready. Sign in to continue.';
    });
  });

  Future<void> _loadReferences() => _loadSection(
    _Section.references,
    () => Future.wait([
      _api.references('buildings/'),
      _api.references('categories/'),
    ]),
    (result) {
      _buildings = result[0];
      _categories = result[1];
      if (!_buildings.any((item) => item.id == _building)) {
        _building = _room = null;
        _rooms = [];
        _loads.remove(_Section.rooms);
        _loadErrors.remove(_Section.rooms);
      }
      if (!_categories.any((item) => item.id == _category)) _category = null;
    },
  );

  Future<void> _chooseBuilding(int? value) async {
    setState(() {
      _building = value;
      _room = null;
      _rooms = [];
      _loads.remove(_Section.rooms);
      _loadErrors.remove(_Section.rooms);
    });
    if (value != null) {
      await _loadRooms(value);
    }
  }

  Future<void> _loadRooms(int building) => _loadSection(
    _Section.rooms,
    () => _api.references('buildings/$building/rooms/'),
    (rooms) => _rooms = rooms,
  );

  bool get _androidPicker =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  Future<void> _validatePickedPhoto(XFile photo) async {
    if (await photo.length() > 5 * 1024 * 1024) {
      throw const ApiError('Choose a photo no larger than 5 MB.');
    }
  }

  Future<void> _recoverPhoto() async {
    if (!_androidPicker) return;
    final session = _api.sessionVersion;
    try {
      final target = await _api.takePhotoTarget();
      if (target == null || !mounted || session != _api.sessionVersion) return;
      final lost = await ImagePicker().retrieveLostData();
      if (lost.exception != null) throw lost.exception!;
      final files = lost.files;
      if (files == null || files.isEmpty) return;
      final photo = files.first;
      await _validatePickedPhoto(photo);
      if (!mounted || session != _api.sessionVersion) return;
      final task = target.task;
      setState(() {
        if (_api.role == 'requester' && task == null) {
          _photo = _recoveredRequestPhoto = photo;
        } else if (_api.role == 'technician' && task != null) {
          _recoveredTaskPhotos[task] = photo;
        }
      });
    } on Exception catch (error) {
      if (mounted && session == _api.sessionVersion) {
        setState(() => _error = _message(error));
      }
    }
  }

  Future<void> _pickPhoto(ValueChanged<XFile> onPicked, {int? task}) =>
      _perform(() async {
        final session = _api.sessionVersion;
        final source = await showModalBottomSheet<ImageSource>(
          context: context,
          builder: (context) => SafeArea(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                ListTile(
                  leading: const Icon(Icons.photo_camera_outlined),
                  title: const Text('Take a photo'),
                  onTap: () => Navigator.pop(context, ImageSource.camera),
                ),
                ListTile(
                  leading: const Icon(Icons.photo_library_outlined),
                  title: const Text('Choose from gallery'),
                  onTap: () => Navigator.pop(context, ImageSource.gallery),
                ),
              ],
            ),
          ),
        );
        if (source == null || session != _api.sessionVersion || !mounted) {
          return;
        }
        if (_androidPicker) await _api.rememberPhotoTarget(task);
        final XFile? photo;
        try {
          photo = await ImagePicker().pickImage(
            source: source,
            maxWidth: 1920,
            maxHeight: 1920,
            imageQuality: 82,
          );
        } finally {
          if (_androidPicker && session == _api.sessionVersion) {
            await _api.takePhotoTarget();
          }
        }
        if (photo case final XFile picked) {
          await _validatePickedPhoto(picked);
          if (mounted && session == _api.sessionVersion) {
            setState(() => onPicked(picked));
          }
        }
      });

  Future<void> _submit() => _perform(() async {
    if (!_submissionReady) return;
    final existing = _submissionKey;
    if (existing != null) {
      if (!_retrySubmission) return;
      final reference = await _api.submissionReference(existing);
      if (reference != null) {
        await _finishSubmission(existing);
        return;
      }
    }
    var payload = _submissionPayload;
    if (payload == null) {
      if (!_requestForm.currentState!.validate()) return;
      final photo = _photo;
      if (photo == null) throw const ApiError('Choose a photo of the issue.');
      await _validatePickedPhoto(photo);
      await _api.saveDraft(_currentDraft, submission: true);
      payload = await _api.loadDraft(submission: true);
      if (payload == null || payload.photo == null) {
        throw const ApiError(
          'The photo could not be saved for upload. Choose it again.',
        );
      }
    }
    final saved = payload;
    final key = existing ?? await _api.rememberSubmission();
    if (!mounted) return;
    setState(() {
      _submissionKey = key;
      _submissionPayload = saved;
      _photo = saved.photo;
      _retrySubmission = false;
      _lockSubmissionFields = true;
    });
    try {
      await _api.submit(
        room: saved.room!,
        category: saved.category!,
        description: saved.description.trim(),
        photo: saved.photo!,
        submissionKey: key,
      );
    } on SubmissionUnconfirmed catch (error) {
      try {
        await _resolveSubmission(key);
      } on SessionExpired {
        rethrow;
      } on Exception {
        throw error;
      }
      return;
    } on ApiError catch (error) {
      if (error.status == 400 || error.status == 413) {
        if (existing == null) await _api.forgetSubmission(key);
        if (mounted) {
          setState(() {
            _submissionKey = existing;
            _submissionPayload = null;
            _retrySubmission = existing != null;
            _lockSubmissionFields = false;
          });
        }
      }
      rethrow;
    }
    await _finishSubmission(key);
  });

  Future<void> _resolveSubmission(String key) async {
    final reference = await _api.submissionReference(key);
    if (reference != null) {
      await _finishSubmission(key);
    } else if (mounted) {
      setState(() {
        _retrySubmission = true;
        _error = 'No confirmed request yet. Retry the same submission when you are ready.';
      });
    }
  }

  Future<void> _finishSubmission(String key) async {
    await _api.saveDraft(null, submission: true);
    await _api.saveDraft(null);
    await _api.forgetSubmission(key);
    if (!mounted) return;
    setState(() {
      _tab = 0;
      _description.clear();
      _building = _room = _category = null;
      _rooms = [];
      _photo = null;
      _loads.remove(_Section.rooms);
      _loads.remove(_Section.requests);
      _loadErrors.remove(_Section.rooms);
      _submissionKey = null;
      _submissionPayload = null;
      _hasDraft = false;
      _lockSubmissionFields = _retrySubmission = false;
      _error = null;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Request submitted successfully.')),
    );
    unawaited(_loadRequests());
  }

  String? _required(String? value) =>
      value == null || value.trim().isEmpty ? 'This field is required.' : null;

  String _campusTime(DateTime? value) {
    if (value == null) return '';
    // Manila currently uses UTC+08:00 year round, independent of device time.
    final manila = value.toUtc().add(const Duration(hours: 8));
    final format = MaterialLocalizations.of(context);
    final time = format.formatTimeOfDay(
      TimeOfDay.fromDateTime(manila),
      alwaysUse24HourFormat: MediaQuery.alwaysUse24HourFormatOf(context),
    );
    return '${format.formatShortDate(manila)} · $time PHT';
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: _signedIn ? _appBar(context) : null,
    body: SafeArea(
      child: _restoring
          ? const Center(child: CircularProgressIndicator())
          : _signedIn
          ? _signedInView(context)
          : _accountScreen(context),
    ),
    bottomNavigationBar: _signedIn && _api.role == 'requester'
        ? NavigationBar(
            selectedIndex: _tab,
            onDestinationSelected: (value) {
              final enteringUpdates = _tab != value && value == 2;
              setState(() => _tab = value);
              if (enteringUpdates && _isLoaded(_Section.notifications)) {
                unawaited(_loadNotifications());
              }
            },
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.inbox_outlined),
                selectedIcon: Icon(Icons.inbox),
                label: 'My requests',
              ),
              NavigationDestination(
                icon: Icon(Icons.add_circle_outline),
                selectedIcon: Icon(Icons.add_circle),
                label: 'New request',
              ),
              NavigationDestination(
                icon: Icon(Icons.notifications_none),
                selectedIcon: Icon(Icons.notifications),
                label: 'Updates',
              ),
            ],
          )
        : _signedIn && _api.role == 'technician'
        ? NavigationBar(
            selectedIndex: _tab,
            onDestinationSelected: (value) => setState(() => _tab = value),
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.home_outlined),
                selectedIcon: Icon(Icons.home),
                label: 'Home',
              ),
              NavigationDestination(
                icon: Icon(Icons.assignment_outlined),
                selectedIcon: Icon(Icons.assignment),
                label: 'Tasks',
              ),
              NavigationDestination(
                icon: Icon(Icons.notifications_none),
                selectedIcon: Icon(Icons.notifications),
                label: 'Notifications',
              ),
              NavigationDestination(
                icon: Icon(Icons.person_outline),
                selectedIcon: Icon(Icons.person),
                label: 'Profile',
              ),
            ],
          )
        : null,
  );

  PreferredSizeWidget _appBar(BuildContext context) => AppBar(
    title: Row(
      children: [
        CircleAvatar(
          backgroundColor: Theme.of(context).colorScheme.primary,
          child: const Icon(Icons.build_rounded, color: Colors.white),
        ),
        const SizedBox(width: 10),
        const Text('Fixora', style: TextStyle(fontWeight: FontWeight.w800)),
      ],
    ),
    actions: [
      IconButton(
        tooltip: 'Profile',
        onPressed: _busy ? null : () => _perform(() => _showProfile(context)),
        icon: const Icon(Icons.person_outline),
      ),
      IconButton(
        tooltip: 'Sign out',
        onPressed: _busy ? null : () => _perform(_signOut),
        icon: const Icon(Icons.logout_rounded),
      ),
    ],
  );

  Widget _accountScreen(BuildContext context) {
    final theme = Theme.of(context);
    final welcome = _accountPage == _AccountPage.welcome;
    final registering = _accountPage == _AccountPage.register;
    return Center(
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 480),
        child: ListView(
          key: ValueKey(_accountPage),
          children: [
            ClipPath(
              clipper: const _AccountWave(),
              child: Container(
                height: welcome ? 275 : 170,
                decoration: BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      const Color(0xFF092D4A),
                      theme.colorScheme.primary,
                    ],
                  ),
                ),
                alignment: Alignment.center,
                padding: const EdgeInsets.only(bottom: 22),
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    color: Colors.white,
                    borderRadius: BorderRadius.circular(24),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Image.asset(
                      'assets/fixora-logo.png',
                      width: welcome ? 104 : 70,
                      height: welcome ? 104 : 70,
                      cacheWidth: welcome ? 312 : 210,
                      fit: BoxFit.contain,
                      semanticLabel: 'Fixora logo',
                    ),
                  ),
                ),
              ),
            ),
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 18, 24, 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    welcome
                        ? 'Welcome to Fixora'
                        : registering
                        ? 'Create an account'
                        : 'Sign in to Fixora',
                    style: theme.textTheme.headlineMedium?.copyWith(
                      color: const Color(0xFF092D4A),
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  if (welcome) ...[
                    const SizedBox(height: 12),
                    Text(
                      'Report a maintenance issue on campus. Open to everyone.',
                      style: theme.textTheme.bodyLarge,
                    ),
                  ],
                  if (_error != null || _accountNotice != null) ...[
                    const SizedBox(height: 12),
                    Semantics(
                      liveRegion: true,
                      child: Text(
                        _error ?? _accountNotice!,
                        style: TextStyle(
                          color: _error == null
                              ? theme.colorScheme.primary
                              : theme.colorScheme.error,
                        ),
                      ),
                    ),
                  ],
                  const SizedBox(height: 24),
                  if (welcome)
                    FilledButton.icon(
                      onPressed: () => _openAccountPage(_AccountPage.login),
                      label: const Text('Get started'),
                      icon: const Icon(Icons.arrow_forward_rounded),
                    )
                  else
                    _accountForm(registering),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _accountForm(bool registering) => AutofillGroup(
    child: Form(
      key: _loginForm,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (registering) ...[
            TextFormField(
              controller: _displayName,
              enabled: !_busy,
              autofillHints: const [AutofillHints.name],
              textInputAction: TextInputAction.next,
              decoration: const InputDecoration(
                labelText: 'Display name',
                prefixIcon: Icon(Icons.badge_outlined),
              ),
              validator: _required,
            ),
            const SizedBox(height: 12),
          ],
          TextFormField(
            controller: _username,
            enabled: !_busy,
            autofillHints: [
              registering ? AutofillHints.newUsername : AutofillHints.username,
            ],
            textInputAction: TextInputAction.next,
            autocorrect: false,
            decoration: const InputDecoration(
              labelText: 'Username',
              prefixIcon: Icon(Icons.person_outline),
            ),
            validator: _required,
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _password,
            enabled: !_busy,
            autofillHints: [
              registering ? AutofillHints.newPassword : AutofillHints.password,
            ],
            obscureText: !_showPassword,
            textInputAction: registering
                ? TextInputAction.next
                : TextInputAction.done,
            onFieldSubmitted: registering || _busy ? null : (_) => _signIn(),
            decoration: InputDecoration(
              labelText: 'Password',
              prefixIcon: const Icon(Icons.lock_outline),
              suffixIcon: IconButton(
                tooltip: _showPassword ? 'Hide password' : 'Show password',
                onPressed: _busy
                    ? null
                    : () => setState(() => _showPassword = !_showPassword),
                icon: Icon(
                  _showPassword
                      ? Icons.visibility_off_outlined
                      : Icons.visibility_outlined,
                ),
              ),
            ),
            validator: (value) =>
                _required(value) ??
                (registering && value!.length < 8
                    ? 'Use at least 8 characters.'
                    : null),
          ),
          if (registering) ...[
            const SizedBox(height: 12),
            TextFormField(
              controller: _confirmPassword,
              enabled: !_busy,
              obscureText: !_showPassword,
              textInputAction: TextInputAction.done,
              onFieldSubmitted: _busy ? null : (_) => _register(),
              decoration: const InputDecoration(
                labelText: 'Confirm password',
                prefixIcon: Icon(Icons.lock_outline),
              ),
              validator: (value) =>
                  _required(value) ??
                  (value != _password.text ? 'Passwords must match.' : null),
            ),
          ],
          const SizedBox(height: 20),
          FilledButton(
            onPressed: _busy ? null : (registering ? _register : _signIn),
            child: Text(
              _busy
                  ? (registering ? 'Creating account?' : 'Signing in?')
                  : (registering ? 'Create account' : 'Sign in'),
            ),
          ),
          TextButton(
            onPressed: _busy
                ? null
                : () => _openAccountPage(
                    registering ? _AccountPage.login : _AccountPage.register,
                  ),
            child: Text(
              registering
                  ? 'Already have an account? Sign in'
                  : 'Create an account',
            ),
          ),
        ],
      ),
    ),
  );

  Widget _signedInView(BuildContext context) {
    if (_api.role == 'technician') return _technicianView(context);
    if (_api.role != 'requester') {
      return _page([
        _empty(
          context,
          Icons.admin_panel_settings_outlined,
          'Administrator account',
          'Use the Fixora web dashboard for administrator actions.',
        ),
      ]);
    }
    final view = switch (_tab) {
      0 => _requestsView(context),
      2 => _updatesView(context),
      _ => _newRequestView(context),
    };
    if (MediaQuery.disableAnimationsOf(context)) return view;
    return view.animate(key: ValueKey(_tab)).fadeIn(duration: 180.ms);
  }

  Widget _technicianView(BuildContext context) {
    if (_tab == 2) return _technicianNotificationsView(context);
    if (_tab == 3) return _technicianProfileView(context);
    if (_tab == 0) return _technicianHomeView(context);
    return _technicianTasksView(context);
  }

  bool _isUncertain(Exception error) {
    if (error is TimeoutException || error is http.ClientException) return true;
    final status = error is ApiError ? error.status : null;
    return status != null && (status >= 500 || (status >= 200 && status < 300));
  }

  Future<void> _changeTask(
    Future<RequestSummary> Function(int id) action, {
    required String expectedStatus,
  }) async {
    final id = _selectedTask!.id;
    RequestSummary current;
    try {
      current = await action(id);
    } on Exception catch (error) {
      final uncertain = _isUncertain(error);
      if (!uncertain && !(error is ApiError && error.status == 409)) {
        rethrow;
      }
      try {
        current = await _api.request(id);
      } on SessionExpired {
        rethrow;
      } on Exception {
        throw error;
      }
      if (current.status != expectedStatus) {
        _updateTask(current);
        rethrow;
      }
    }
    _updateTask(current);
  }

  void _updateTask(RequestSummary updated) {
    if (!mounted) return;
    setState(
      () => _applyRequests([
        for (final item in _requests) item.id == updated.id ? updated : item,
      ]),
    );
  }

  Future<void> _saveProgress() async {
    final id = _selectedTask!.id;
    final pending = _pendingProgress.putIfAbsent(
      id,
      () => (key: FixoraApi.newOperationKey(), note: _workNote.text.trim()),
    );
    try {
      await _api.addProgress(id, pending.note, pending.key);
    } on Exception catch (error) {
      if (_isUncertain(error)) {
        throw const ApiError(
          'This progress note is unconfirmed. Retry Save progress to check the same note.',
        );
      }
      _pendingProgress.remove(id);
      rethrow;
    }
    _pendingProgress.remove(id);
    if (mounted) _workNote.clear();
  }

  Widget _technicianHomeView(BuildContext context) => _page([
    _sectionFeedback(_Section.requests, _loadRequests),
    _sectionFeedback(_Section.notifications, _loadNotifications),
    Text(
      'Technician home',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Your assigned maintenance work at a glance.'),
    const SizedBox(height: 20),
    Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${_requestCount ?? _requests.length}',
              style: Theme.of(context).textTheme.displaySmall
                  ?.copyWith(fontWeight: FontWeight.w800),
            ),
            Text(_requestCount == null ? 'Loaded tasks' : 'Assigned tasks'),
            const SizedBox(height: 14),
            FilledButton.icon(
              onPressed: () => setState(() => _tab = 1),
              icon: const Icon(Icons.assignment_outlined),
              label: const Text('Open tasks'),
            ),
          ],
        ),
      ),
    ),
    const SizedBox(height: 16),
    if (_notifications.isNotEmpty)
      Text(
        '${_notifications.where((item) => !item.read).length} unread in loaded notifications',
        style: Theme.of(context).textTheme.titleMedium
            ?.copyWith(fontWeight: FontWeight.w700),
      ),
  ]);

  Widget _technicianTasksView(BuildContext context) => _page([
    if (_selectedTask == null) ...[
      _sectionFeedback(_Section.requests, _loadRequests),
      Text(
        'Technician tasks',
        style: Theme.of(context).textTheme.headlineSmall
            ?.copyWith(fontWeight: FontWeight.w800),
      ),
      const Text('Assigned work from your queue'),
      if (_requests.isEmpty && _isLoaded(_Section.requests))
        _empty(
          context,
          Icons.assignment_outlined,
          'No assigned tasks',
          'Assigned requests will appear here.',
        )
      else
        ..._requests.map(
          (item) => Card(
            child: ListTile(
              leading: const CircleAvatar(child: Icon(Icons.build_outlined)),
              title: Text(
                item.title,
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              subtitle: Text(
                '${item.roomName} · ${item.categoryName}',
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
              ),
              trailing: Chip(label: Text(item.status.replaceAll('_', ' '))),
              selected: _selectedTask?.id == item.id,
              onTap: _busy
                  ? null
                  : () => setState(() {
                      if (_selectedTask?.id != item.id) {
                        _workNote.text = _pendingProgress[item.id]?.note ?? '';
                        _completionPhoto = _recoveredTaskPhotos[item.id];
                      }
                      _selectedTask = item;
                    }),
            ),
          ),
        ),
      _loadMore(_Section.requests),
    ] else ...[
      Align(
        alignment: Alignment.centerLeft,
        child: OutlinedButton.icon(
          onPressed: _busy
              ? null
              : () => setState(() {
                  _selectedTask = null;
                  _error = null;
                }),
          icon: const Icon(Icons.arrow_back),
          label: const Text('Assigned tasks'),
        ),
      ),
      const SizedBox(height: 16),
      Text(
        _selectedTask!.title,
        style: Theme.of(context).textTheme.titleMedium
            ?.copyWith(fontWeight: FontWeight.w700),
      ),
      const SizedBox(height: 10),
      Text(
        '${_selectedTask!.roomName} · ${_selectedTask!.categoryName} · Priority: ${_selectedTask!.priority}',
        style: Theme.of(context).textTheme.bodyMedium,
      ),
      const SizedBox(height: 8),
      Text(_selectedTask!.description),
      SelectableText('Reference ${_selectedTask!.reference}'),
      const SizedBox(height: 10),
      if (_selectedTask!.status == 'in_progress') ...[
        TextField(
          controller: _workNote,
          enabled: !_busy,
          readOnly: _progressUnconfirmed,
          onChanged: (_) => setState(() {}),
          minLines: 2,
          maxLines: 4,
          decoration: const InputDecoration(
            labelText: 'Progress or completion note',
          ),
        ),
        const SizedBox(height: 10),
        OutlinedButton.icon(
          onPressed: _busy
              ? null
              : () => _pickPhoto((photo) {
                  _completionPhoto = photo;
                  _recoveredTaskPhotos[_selectedTask!.id] = photo;
                }, task: _selectedTask!.id),
          icon: const Icon(Icons.add_a_photo_outlined),
          label: Text(
            _completionPhoto == null
                ? 'Add completion photo'
                : _completionPhoto!.name,
          ),
        ),
      ],
      const SizedBox(height: 10),
      Wrap(
        spacing: 8,
        runSpacing: 8,
        children: [
          if (_selectedTask!.status == 'assigned')
            FilledButton.icon(
              onPressed: _busy
                  ? null
                  : () => _perform(() async {
                      await _changeTask(
                        (id) => _api.startRequest(id),
                        expectedStatus: 'in_progress',
                      );
                    }),
              icon: const Icon(Icons.play_arrow),
              label: const Text('Start work'),
            ),
          if (_selectedTask!.status == 'in_progress') ...[
            OutlinedButton.icon(
              onPressed: _busy || _workNote.text.trim().isEmpty
                  ? null
                  : () => _perform(_saveProgress),
              icon: const Icon(Icons.note_add_outlined),
              label: const Text('Save progress'),
            ),
            FilledButton.icon(
              onPressed:
                  _busy ||
                      _progressUnconfirmed ||
                      _completionPhoto == null ||
                      _workNote.text.trim().isEmpty
                  ? null
                  : () => _perform(() async {
                      await _changeTask(
                        (id) => _api.completeRequest(
                          id,
                          _workNote.text.trim(),
                          _completionPhoto!,
                        ),
                        expectedStatus: 'completed',
                      );
                      if (mounted) {
                        _workNote.clear();
                        setState(() {
                          _completionPhoto = null;
                          _recoveredTaskPhotos.remove(_selectedTask?.id);
                        });
                      }
                    }),
              icon: const Icon(Icons.check_circle_outline),
              label: const Text('Complete task'),
            ),
          ],
        ],
      ),
      const SizedBox(height: 16),
      _evidenceGallery(_selectedTask!.id),
      const SizedBox(height: 10),
      _taskHistory(_selectedTask!.id),
    ],
    const SizedBox(height: 12),
    if (_notifications.isNotEmpty) ...[
      Text(
        'Notifications',
        style: Theme.of(context).textTheme.titleMedium
            ?.copyWith(fontWeight: FontWeight.w700),
      ),
      ..._notifications
          .take(5)
          .map(
            (item) => ListTile(
              dense: true,
              leading: Icon(
                item.read
                    ? Icons.notifications_none
                    : Icons.notifications_active,
              ),
              title: Text(item.kind),
              subtitle: Text(item.requestTitle),
              onTap: item.read ? null : () => _markRead(item.id),
            ),
          ),
      const SizedBox(height: 8),
    ],
    OutlinedButton.icon(
      onPressed: _busy ? null : () => _perform(_loadInbox),
      icon: const Icon(Icons.refresh),
      label: const Text('Refresh assigned tasks'),
    ),
  ], key: ValueKey(_selectedTask?.id));

  Widget _technicianNotificationsView(BuildContext context) => _page([
    _sectionFeedback(_Section.notifications, _loadNotifications),
    Text(
      'Notifications',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Assignment and request updates.'),
    const SizedBox(height: 18),
    if (_notifications.isEmpty && _isLoaded(_Section.notifications))
      _empty(
        context,
        Icons.notifications_none,
        'No notifications',
        'New assignments and updates will appear here.',
      ),
    TextButton(
      onPressed: _loads.containsKey(_Section.notifications)
          ? null
          : _loadNotifications,
      child: const Text('Refresh notifications'),
    ),
    ..._notifications.map(
      (item) => Card(
        margin: const EdgeInsets.only(bottom: 10),
        child: ListTile(
          leading: Icon(
            item.read ? Icons.notifications_none : Icons.notifications_active,
          ),
          title: Text(item.kind),
          subtitle: Text(item.requestTitle),
          onTap: item.read ? null : () => _markRead(item.id),
        ),
      ),
    ),
    _loadMore(_Section.notifications),
  ]);

  Widget _technicianProfileView(BuildContext context) => _page([
    Text(
      'Profile',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 8),
    const Text('Manage your technician account.'),
    const SizedBox(height: 18),
    Card(
      child: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Icon(Icons.person_outline, size: 48),
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _busy
                  ? null
                  : () => _perform(() => _showProfile(context)),
              icon: const Icon(Icons.edit_outlined),
              label: const Text('Edit profile'),
            ),
          ],
        ),
      ),
    ),
  ]);

  Widget _taskHistory(int requestId) => _RetryableContent<List<dynamic>>(
    key: ValueKey(('history', requestId, _selectedTask?.status)),
    load: () => _api.history(requestId),
    errorMessage: 'Work history could not be loaded.',
    content: (context, events) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'Status history',
            style: Theme.of(context).textTheme.titleMedium
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          ...events.map(
            (event) => Text(
              '${event['from_status'] ?? 'New'} → ${event['to_status'] ?? 'Updated'} · ${_campusTime(DateTime.tryParse(event['created_at'] as String? ?? ''))}',
            ),
          ),
        ],
      );
    },
  );

  Widget _page(List<Widget> children, {Key? key}) => ListView(
    key: key ?? ValueKey(_tab),
    padding: const EdgeInsets.fromLTRB(20, 12, 20, 28),
    children: [
      if (_busy) const LinearProgressIndicator(minHeight: 3),
      if (_error != null)
        Padding(
          padding: const EdgeInsets.only(top: 12),
          child: Text(
            _error!,
            style: TextStyle(color: Theme.of(context).colorScheme.error),
          ),
        ),
      ...children,
    ],
  );

  bool _isLoaded(_Section section) =>
      !_loads.containsKey(section) && !_loadErrors.containsKey(section);

  Widget _sectionFeedback(_Section section, Future<void> Function() retry) {
    if (_loads.containsKey(section)) {
      return const LinearProgressIndicator(minHeight: 3);
    }
    final error = _loadErrors[section];
    if (error == null) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(error),
        TextButton(onPressed: retry, child: const Text('Try again')),
      ],
    );
  }

  Widget _newRequestView(BuildContext context) {
    final loadingDraft = _loads.containsKey(_Section.draft);
    final form = Form(
      key: _requestForm,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'New maintenance request',
            style: Theme.of(context).textTheme.titleLarge
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 18),
          _sectionFeedback(_Section.references, _loadReferences),
          _sectionFeedback(_Section.rooms, () => _loadRooms(_building!)),
          _sectionFeedback(_Section.submission, _loadPendingSubmission),
          _sectionFeedback(_Section.draft, _loadDraft),
          if (_hasDraft) const Text('Saved draft'),
          if (_submissionKey != null)
            const Text(
              'There is an upload to confirm. Check it before submitting another request.',
            ),
          _dropdown('Building', _building, _buildings, _chooseBuilding),
          const SizedBox(height: 12),
          _dropdown(
            'Room',
            _room,
            _rooms,
            (value) => setState(() => _room = value),
          ),
          const SizedBox(height: 12),
          _dropdown(
            'Category',
            _category,
            _categories,
            (value) => setState(() => _category = value),
          ),
          if (_buildings.isEmpty || _categories.isEmpty)
            TextButton(
              onPressed: () => _perform(_loadReferences),
              child: const Text('Reload choices'),
            ),
          TextFormField(
            controller: _description,
            maxLength: 2000,
            minLines: 3,
            maxLines: 5,
            readOnly: _busy || loadingDraft || _lockSubmissionFields,
            decoration: const InputDecoration(
              labelText: 'Describe the issue',
              alignLabelWithHint: true,
            ),
            validator: _required,
          ),
          const SizedBox(height: 6),
          OutlinedButton.icon(
            onPressed: _busy || loadingDraft || _lockSubmissionFields
                ? null
                : () => _pickPhoto((photo) => _photo = photo),
            icon: const Icon(Icons.add_a_photo_outlined),
            label: Text(
              _photo == null ? 'Add a photo' : 'Change attached photo',
              overflow: TextOverflow.ellipsis,
            ),
          ),
          Wrap(
            spacing: 8,
            children: [
              TextButton(
                onPressed: _busy || loadingDraft || _submissionKey != null
                    ? null
                    : () => _perform(_saveDraft),
                child: const Text('Save draft'),
              ),
              if (_hasDraft)
                TextButton(
                  onPressed: _busy || loadingDraft || _submissionKey != null
                      ? null
                      : () => _perform(_discardDraft),
                  child: const Text('Discard draft'),
                ),
            ],
          ),
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: _busy || loadingDraft || !_submissionReady
                ? null
                : _submissionKey != null && !_retrySubmission
                ? () => _perform(() => _resolveSubmission(_submissionKey!))
                : _submit,
            icon: const Icon(Icons.send_rounded),
            label: Text(
              _submissionKey == null
                  ? 'Submit request'
                  : _retrySubmission
                  ? 'Retry submission'
                  : 'Check submission',
            ),
          ),
        ],
      ),
    );
    return _page([
      Text(
        'Good to see you',
        style: Theme.of(context).textTheme.labelLarge?.copyWith(
          color: Theme.of(context).colorScheme.primary,
          fontWeight: FontWeight.w700,
        ),
      ),
      const SizedBox(height: 5),
      Text(
        'What needs attention?',
        style: Theme.of(context).textTheme.headlineSmall
            ?.copyWith(fontWeight: FontWeight.w800),
      ),
      const SizedBox(height: 20),
      Card(
        child: Padding(padding: const EdgeInsets.all(20), child: form),
      ),
    ]).animate().fadeIn(duration: 350.ms).slideY(begin: .04, end: 0);
  }

  Widget _dropdown(
    String label,
    int? selected,
    List<ReferenceOption> options,
    ValueChanged<int?> onChanged,
  ) => DropdownButtonFormField<int>(
    key: ValueKey((label, selected)),
    initialValue: options.any((item) => item.id == selected) ? selected : null,
    isExpanded: true,
    decoration: InputDecoration(labelText: label),
    items: [
      for (final option in options)
        DropdownMenuItem(
          value: option.id,
          child: Text(option.name, overflow: TextOverflow.ellipsis),
        ),
    ],
    onChanged:
        _busy ||
            _loads.containsKey(_Section.draft) ||
            _lockSubmissionFields ||
            options.isEmpty
        ? null
        : onChanged,
    validator: (value) => value == null ? 'Select a field.' : null,
  );

  Widget _requestsView(BuildContext context) => _page([
    _sectionFeedback(_Section.requests, _loadRequests),
    Text(
      'My requests',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Follow the progress of your maintenance reports.'),
    const SizedBox(height: 18),
    TextButton(
      onPressed: _loads.containsKey(_Section.requests) ? null : _loadRequests,
      child: const Text('Refresh requests'),
    ),
    if (_requests.isEmpty && _isLoaded(_Section.requests))
      _empty(
        context,
        Icons.inbox_outlined,
        'No requests yet',
        'Your submitted requests will appear here.',
      ),
    ..._requests.map((item) => _requestCard(context, item)),
    _loadMore(_Section.requests),
  ]);

  Widget _requestCard(BuildContext context, RequestSummary item) => Card(
    margin: const EdgeInsets.only(bottom: 12),
    child: ListTile(
      contentPadding: const EdgeInsets.all(16),
      leading: CircleAvatar(
        backgroundColor: Theme.of(context).colorScheme.secondaryContainer,
        child: const Icon(Icons.handyman_outlined),
      ),
      title: Text(
        item.title,
        style: const TextStyle(fontWeight: FontWeight.w700),
      ),
      subtitle: Text(
        '${item.roomName} ? ${item.categoryName}',
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      trailing: Chip(
        label: Text(
          item.status.replaceAll('_', ' '),
          style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
        ),
      ),
      onTap: () => _showRequest(context, item),
    ),
  ).animate().fadeIn(duration: 250.ms).slideX(begin: .04, end: 0);

  String _updateHeadline(NotificationItem item) => switch (item.eventStatus) {
    'submitted' => 'Request received',
    'under_review' => 'Under review',
    'assigned' => 'Technician assigned',
    'in_progress' => 'Work in progress',
    'completed' => 'Repair completed',
    'closed' => 'Request closed',
    _ => item.kind == 'assignment' ? 'Technician assigned' : 'Request updated',
  };

  Widget _updatesView(BuildContext context) => _page([
    _sectionFeedback(_Section.notifications, _loadNotifications),
    Text(
      'Updates',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Notifications about your requests.'),
    const SizedBox(height: 18),
    TextButton(
      onPressed: _loads.containsKey(_Section.notifications)
          ? null
          : _loadNotifications,
      child: const Text('Refresh updates'),
    ),
    if (_notifications.isEmpty && _isLoaded(_Section.notifications))
      _empty(
        context,
        Icons.notifications_none,
        'You are all caught up',
        'New request updates will appear here.',
      ),
    ..._notifications.map(
      (item) => Card(
        margin: const EdgeInsets.only(bottom: 10),
        child: ListTile(
          leading: CircleAvatar(
            child: Icon(
              item.read ? Icons.notifications_none : Icons.notifications_active,
            ),
          ),
          title: Text(
            _updateHeadline(item),
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          subtitle: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(item.requestTitle),
              if (item.roomName case final String room) Text(room),
              if (item.createdAt != null) Text(_campusTime(item.createdAt)),
            ],
          ),
          trailing: item.read
              ? null
              : const Icon(Icons.circle, size: 10, semanticLabel: 'Unread'),
          onTap: _busy || (item.read && item.requestId == null)
              ? null
              : () => _openUpdate(item),
        ),
      ),
    ),
    _loadMore(_Section.notifications),
  ]);

  Widget _empty(
    BuildContext context,
    IconData icon,
    String title,
    String message,
  ) => Card(
    child: Padding(
      padding: const EdgeInsets.all(28),
      child: Column(
        children: [
          Icon(icon, size: 42, color: Theme.of(context).colorScheme.primary),
          const SizedBox(height: 12),
          Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 5),
          Text(message, textAlign: TextAlign.center),
        ],
      ),
    ),
  );

  Future<void> _showProfile(BuildContext context) async {
    final profile = await _api.profile();
    if (!context.mounted) return;
    await showDialog<void>(
      context: context,
      builder: (_) => ProfileDialog(
        initialName: '${profile['display_name'] ?? ''}',
        onSave: _api.updateProfile,
      ),
    );
  }

  Widget _evidenceGallery(int requestId) =>
      _RetryableContent<List<AttachmentItem>>(
        key: ValueKey(('evidence', requestId, _selectedTask?.status)),
        load: () => _api.attachments(requestId),
        errorMessage: 'Evidence could not be loaded.',
        content: (context, items) {
          if (items.isEmpty) return const Text('No evidence photos available.');
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Evidence photos',
                style: Theme.of(context).textTheme.titleMedium
                    ?.copyWith(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 8),
              SizedBox(
                height: 150,
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  itemCount: items.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 10),
                  itemBuilder: (context, index) => SizedBox(
                    width: 190,
                    child: _RetryableContent<Uint8List>(
                      key: ValueKey((requestId, items[index].id)),
                      load: () => _api.attachmentContent(
                        requestId,
                        items[index].id,
                        preview: true,
                      ),
                      errorMessage: 'Photo could not be loaded.',
                      content: (context, image) => InkWell(
                        onTap: () => _showEvidence(requestId, items[index]),
                        child: ClipRRect(
                          borderRadius: BorderRadius.circular(16),
                          child: Image.memory(
                            image,
                            width: 190,
                            height: 150,
                            fit: BoxFit.cover,
                            semanticLabel:
                                'Open ${items[index].purpose} evidence',
                          ),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ],
          );
        },
      );

  Future<void> _showEvidence(int requestId, AttachmentItem attachment) =>
      showDialog<void>(
        context: context,
        builder: (context) => Dialog(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Align(
                alignment: Alignment.centerRight,
                child: IconButton(
                  tooltip: 'Close photo',
                  onPressed: () => Navigator.pop(context),
                  icon: const Icon(Icons.close),
                ),
              ),
              Flexible(
                child: _RetryableContent<Uint8List>(
                  load: () => _api.attachmentContent(requestId, attachment.id),
                  errorMessage: 'Original photo could not be loaded.',
                  content: (context, image) => InteractiveViewer(
                    child: Image.memory(image, fit: BoxFit.contain),
                  ),
                ),
              ),
            ],
          ),
        ),
      );

  Future<void> _showRequest(
    BuildContext context,
    RequestSummary item,
  ) => showModalBottomSheet<void>(
    context: context,
    showDragHandle: true,
    isScrollControlled: true,
    builder: (context) => SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(22, 4, 22, 28),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            item.title,
            style: Theme.of(context).textTheme.titleLarge
                ?.copyWith(fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 12),
          SelectableText('Reference ${item.reference}'),
          Chip(label: Text(item.status.replaceAll('_', ' '))),
          if (item.submittedAt != null)
            Text('Submitted ${_campusTime(item.submittedAt)}'),
          const SizedBox(height: 16),
          Text(item.description, style: Theme.of(context).textTheme.bodyLarge),
          const SizedBox(height: 14),
          _evidenceGallery(item.id),
          const SizedBox(height: 14),
          Text(
            'Status timeline',
            style: Theme.of(context).textTheme.titleMedium
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 6),
          _RetryableContent<List<dynamic>>(
            load: () => _api.history(item.id),
            errorMessage: 'Timeline could not be loaded.',
            content: (context, events) => events.isEmpty
                ? const Text('No timeline entries yet.')
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      for (final rawEvent in events)
                        if (rawEvent is Map<String, dynamic>)
                          Padding(
                            padding: const EdgeInsets.symmetric(vertical: 3),
                            child: Text(
                              '${rawEvent['to_status'] ?? 'Update'} · ${_campusTime(DateTime.tryParse(rawEvent['created_at'] as String? ?? ''))}',
                            ),
                          ),
                    ],
                  ),
          ),
          if (item.status == 'completed' && !item.acknowledged) ...[
            const SizedBox(height: 12),
            FilledButton.icon(
              onPressed: _busy
                  ? null
                  : () => _perform(() async {
                      await _acknowledge(item.id);
                      if (context.mounted) Navigator.pop(context);
                      await _loadInbox();
                    }),
              icon: const Icon(Icons.thumb_up_alt_outlined),
              label: const Text('Acknowledge resolution'),
            ),
          ],
          if (item.status == 'submitted') ...[
            const SizedBox(height: 12),
            OutlinedButton.icon(
              onPressed: _busy
                  ? null
                  : () async {
                      Navigator.pop(context);
                      await _editRequest(item);
                    },
              icon: const Icon(Icons.edit_outlined),
              label: const Text('Edit request'),
            ),
          ],
          const SizedBox(height: 16),
          OutlinedButton.icon(
            onPressed: () => Navigator.pop(context),
            icon: const Icon(Icons.close),
            label: const Text('Close'),
          ),
        ],
      ),
    ),
  );

  Future<void> _editRequest(RequestSummary item) async {
    await showDialog<void>(
      context: context,
      builder: (_) => EditRequestDialog(
        initialDescription: item.description,
        onSave: (description) =>
            _api.updateRequest(item.id, description: description),
      ),
    );
    await _loadInbox();
  }

  Future<void> _acknowledge(int id) async {
    try {
      await _api.acknowledge(id);
    } on Exception catch (error) {
      if (!_isUncertain(error)) rethrow;
      if (!(await _api.request(id)).acknowledged) rethrow;
    }
  }
}

class _RetryableContent<T> extends StatefulWidget {
  const _RetryableContent({
    super.key,
    required this.load,
    required this.content,
    required this.errorMessage,
  });

  final Future<T> Function() load;
  final Widget Function(BuildContext, T) content;
  final String errorMessage;

  @override
  State<_RetryableContent<T>> createState() => _RetryableContentState<T>();
}

class _RetryableContentState<T> extends State<_RetryableContent<T>> {
  late Future<T> _future = widget.load();

  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
    future: _future,
    builder: (context, snapshot) {
      if (snapshot.connectionState != ConnectionState.done) {
        return const LinearProgressIndicator();
      }
      if (snapshot.hasError) {
        return Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(widget.errorMessage),
            TextButton(
              onPressed: () => setState(() => _future = widget.load()),
              child: const Text('Try again'),
            ),
          ],
        );
      }
      return widget.content(context, snapshot.requireData);
    },
  );
}

class ProfileDialog extends StatefulWidget {
  const ProfileDialog({
    required this.initialName,
    required this.onSave,
    super.key,
  });
  final String initialName;
  final Future<void> Function(String) onSave;

  @override
  State<ProfileDialog> createState() => _ProfileDialogState();
}

class _ProfileDialogState extends State<ProfileDialog> {
  late final TextEditingController _controller = TextEditingController(
    text: widget.initialName,
  );
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final value = _controller.text.trim();
    if (value.isEmpty) {
      setState(() => _error = 'Enter a display name.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await widget.onSave(value);
      if (mounted) Navigator.pop(context);
    } on ApiError catch (error) {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = error.message;
        });
      }
    } on Exception {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = 'Could not save the profile.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Profile'),
    content: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        TextField(
          controller: _controller,
          decoration: const InputDecoration(labelText: 'Display name'),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
      ],
    ),
    actions: [
      TextButton(
        onPressed: _saving ? null : () => Navigator.pop(context),
        child: const Text('Cancel'),
      ),
      FilledButton(
        onPressed: _saving ? null : _save,
        child: Text(_saving ? 'Saving...' : 'Save'),
      ),
    ],
  );
}

class EditRequestDialog extends StatefulWidget {
  const EditRequestDialog({
    required this.initialDescription,
    required this.onSave,
    super.key,
  });
  final String initialDescription;
  final Future<void> Function(String) onSave;

  @override
  State<EditRequestDialog> createState() => _EditRequestDialogState();
}

class _EditRequestDialogState extends State<EditRequestDialog> {
  late final TextEditingController _controller = TextEditingController(
    text: widget.initialDescription,
  );
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final value = _controller.text.trim();
    if (value.isEmpty) {
      setState(() => _error = 'Enter a description.');
      return;
    }
    setState(() {
      _saving = true;
      _error = null;
    });
    try {
      await widget.onSave(value);
      if (mounted) Navigator.pop(context);
    } on ApiError catch (error) {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = error.message;
        });
      }
    } on Exception {
      if (mounted) {
        setState(() {
          _saving = false;
          _error = 'Could not save the request.';
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Edit request'),
    content: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        TextField(
          controller: _controller,
          minLines: 3,
          maxLines: 6,
          maxLength: 2000,
          decoration: const InputDecoration(labelText: 'Description'),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _error!,
              style: TextStyle(color: Theme.of(context).colorScheme.error),
            ),
          ),
      ],
    ),
    actions: [
      TextButton(
        onPressed: _saving ? null : () => Navigator.pop(context),
        child: const Text('Cancel'),
      ),
      FilledButton(
        onPressed: _saving ? null : _save,
        child: Text(_saving ? 'Saving...' : 'Save changes'),
      ),
    ],
  );
}

class _AccountWave extends CustomClipper<Path> {
  const _AccountWave();

  @override
  Path getClip(Size size) => Path()
    ..lineTo(0, size.height - 22)
    ..cubicTo(
      size.width * .38,
      size.height - 72,
      size.width * .67,
      size.height + 32,
      size.width,
      size.height - 20,
    )
    ..lineTo(size.width, 0)
    ..close();

  @override
  bool shouldReclip(_AccountWave oldClipper) => false;
}
