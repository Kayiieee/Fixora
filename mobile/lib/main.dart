import 'dart:async';

import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import 'fixora_api.dart';

void main() => runApp(const FixoraApp());

class FixoraApp extends StatelessWidget {
  const FixoraApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'Fixora',
    theme: ThemeData(
      colorScheme: ColorScheme.fromSeed(seedColor: const Color(0xFF0F766E)),
      useMaterial3: true,
      scaffoldBackgroundColor: const Color(0xFFF5F8FA),
      appBarTheme: const AppBarTheme(centerTitle: false, elevation: 0, backgroundColor: Color(0xFFF5F8FA)),
      inputDecorationTheme: const InputDecorationTheme(
        filled: true,
        fillColor: Colors.white,
        border: OutlineInputBorder(borderRadius: BorderRadius.all(Radius.circular(12)), borderSide: BorderSide.none),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.all(Radius.circular(12)), borderSide: BorderSide(color: Color(0xFFE4E7EC))),
      ),
      cardTheme: const CardThemeData(margin: EdgeInsets.symmetric(vertical: 6), elevation: 0, shape: RoundedRectangleBorder(borderRadius: BorderRadius.all(Radius.circular(16)))),
    ),
    home: const RequestScreen(),
  );
}

class RequestScreen extends StatefulWidget {
  const RequestScreen({super.key});

  @override
  State<RequestScreen> createState() => _RequestScreenState();
}

class _RequestScreenState extends State<RequestScreen> {
  final _api = FixoraApi();
  final _form = GlobalKey<FormState>();
  final _username = TextEditingController();
  final _password = TextEditingController();
  final _description = TextEditingController();
  var _signedIn = false;
  var _busy = false;
  String? _error;
  String? _reference;
  List<ReferenceOption> _buildings = [];
  List<ReferenceOption> _rooms = [];
  List<ReferenceOption> _categories = [];
  List<RequestSummary> _requests = [];
  List<NotificationItem> _notifications = [];
  RequestSummary? _selectedTask;
  final _workNote = TextEditingController();
  XFile? _completionPhoto;
  int? _building;
  int? _room;
  int? _category;
  XFile? _photo;

  @override
  void initState() {
    super.initState();
    _restoreSession();
  }

  Future<void> _restoreSession() async {
    final restored = await _api.restoreSession();
    if (!mounted || !restored) return;
    setState(() => _signedIn = true);
    if (_api.role == 'requester') await _loadReferences();
    await _loadInbox();
  }

  Future<void> _loadInbox() async {
    final results = await Future.wait([_api.requests(), _api.notifications()]);
    if (mounted) setState(() { _requests = results[0] as List<RequestSummary>; _notifications = results[1] as List<NotificationItem>; });
  }

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    _description.dispose();
    _workNote.dispose();
    super.dispose();
  }

  Future<void> _perform(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } on ApiError catch (error) {
      if (mounted) {
        setState(() {
          if (error.status == 401) _signedIn = false;
          _error = error.message;
        });
      }
    } on TimeoutException {
      if (mounted) {
        setState(() => _error = 'The server took too long to respond.');
      }
    } on PlatformException {
      if (mounted) {
        setState(() => _error = 'Could not open the Android photo picker.');
      }
    } on Exception {
      if (mounted) {
        setState(
          () => _error =
              'Could not connect. Check the Fixora server and try again.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signIn() => _perform(() async {
    if (!_form.currentState!.validate()) return;
    await _api.signIn(_username.text.trim(), _password.text);
    if (!mounted) return;
    _password.clear();
    setState(() {
      _signedIn = true;
      _reference = null;
      _building = _room = _category = null;
      _buildings = _rooms = _categories = [];
      _description.clear();
      _photo = null;
    });
    if (_api.role == 'requester') await _loadReferences();
    await _loadInbox();
  });

  Future<void> _loadReferences() async {
    final results = await Future.wait([
      _api.references('buildings/'),
      _api.references('categories/'),
    ]);
    if (mounted) {
      setState(() {
        _buildings = results[0];
        _categories = results[1];
      });
    }
  }

  Future<void> _selectBuilding(int? id) => _perform(() async {
    setState(() {
      _building = id;
      _room = null;
      _rooms = [];
    });
    if (id == null) return;
    final rooms = await _api.references('buildings/$id/rooms/');
    if (mounted) setState(() => _rooms = rooms);
  });

  Future<void> _pickPhoto() => _perform(() async {
    final image = await ImagePicker().pickImage(source: ImageSource.gallery);
    if (mounted && image != null) setState(() => _photo = image);
  });

  Future<void> _pickCompletionPhoto() => _perform(() async {
    final image = await ImagePicker().pickImage(source: ImageSource.gallery);
    if (mounted && image != null) setState(() => _completionPhoto = image);
  });

  Future<void> _submit() => _perform(() async {
    if (!_form.currentState!.validate()) return;
    final photo = _photo;
    if (photo == null) throw const ApiError('Choose a photo of the issue.');
    final reference = await _api.submit(
      room: _room!,
      category: _category!,
      description: _description.text.trim(),
      photo: photo,
    );
    if (!mounted) return;
    setState(() => _reference = reference);
  });

  String? _requireText(String? text) =>
      text == null || text.trim().isEmpty ? 'This field is required.' : null;

  Widget _dropdown({
    required Key key,
    required String label,
    required int? selected,
    required List<ReferenceOption> options,
    required ValueChanged<int?> onChanged,
  }) => DropdownButtonFormField<int>(
    key: key,
    initialValue: selected,
    isExpanded: true,
    decoration: InputDecoration(labelText: label),
    items: [
      for (final option in options)
        DropdownMenuItem(
          value: option.id,
          child: Text(option.name, overflow: TextOverflow.ellipsis),
        ),
    ],
    onChanged: _busy || options.isEmpty ? null : onChanged,
    validator: (_) =>
        selected == null ? 'Select a ${label.toLowerCase()}.' : null,
  );

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: const Text('Fixora'),
      actions: [
        if (_signedIn)
          TextButton(
            onPressed: _busy
                ? null
                : () => _perform(() async {
                    setState(() => _signedIn = false);
                    await _api.signOut();
                  }),
            child: const Text('Sign out'),
          ),
      ],
    ),
    body: SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (_busy) const LinearProgressIndicator(),
          if (_error != null)
            Padding(
              padding: const EdgeInsets.symmetric(vertical: 12),
              child: Text(
                _error!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          if (!_signedIn)
            Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  TextFormField(
                    controller: _username,
                    decoration: const InputDecoration(labelText: 'Username'),
                    validator: _requireText,
                    enabled: !_busy,
                  ),
                  TextFormField(
                    controller: _password,
                    obscureText: true,
                    decoration: const InputDecoration(labelText: 'Password'),
                    validator: _requireText,
                    enabled: !_busy,
                  ),
                  const SizedBox(height: 16),
                  FilledButton(
                    onPressed: _busy ? null : _signIn,
                    child: const Text('Sign in'),
                  ),
                ],
              ),
            )
          else if (_api.role == 'technician') ...[
            Text('Technician tasks', style: Theme.of(context).textTheme.titleLarge),
            if (_requests.isEmpty) const Text('No assigned tasks.') else ..._requests.map((item) => ListTile(title: Text(item.reference), subtitle: Text(item.description), trailing: Text(item.status), onTap: () => setState(() => _selectedTask = item))),
            if (_selectedTask != null) ...[
              const Divider(), Text('Selected: ${_selectedTask!.reference}'),
              FilledButton(onPressed: _busy ? null : () => _perform(() async { await _api.startRequest(_selectedTask!.id); await _loadInbox(); }), child: const Text('Start work')),
              TextField(controller: _workNote, maxLines: 3, decoration: const InputDecoration(labelText: 'Work note')),
              OutlinedButton(onPressed: _busy ? null : _pickCompletionPhoto, child: const Text('Choose completion photo')),
              if (_completionPhoto != null) Text(_completionPhoto!.name),
              FilledButton(onPressed: _busy || _completionPhoto == null ? null : () => _perform(() async { await _api.completeRequest(_selectedTask!.id, _workNote.text.trim(), _completionPhoto!); await _loadInbox(); }), child: const Text('Complete task')),
            ],
          ]
          else if (_api.role != 'requester') ...[
            Text('Administrator workspace', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 8), const Text('Use the Fixora web operations dashboard for administrator actions.'),
          ]
          else if (_reference != null) ...[
            const Text('Request submitted'),
            const SizedBox(height: 8),
            SelectableText('Reference: $_reference'),
            const SizedBox(height: 16),
            FilledButton(
              onPressed: () => setState(() {
                _reference = null;
                _description.clear();
                _photo = null;
              }),
              child: const Text('New request'),
            ),
          ] else
            Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Text(
                    'New maintenance request',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  _dropdown(
                    key: const ValueKey('building'),
                    label: 'Building',
                    selected: _building,
                    options: _buildings,
                    onChanged: _selectBuilding,
                  ),
                  _dropdown(
                    key: ValueKey(_building),
                    label: 'Room',
                    selected: _room,
                    options: _rooms,
                    onChanged: (id) => setState(() => _room = id),
                  ),
                  _dropdown(
                    key: const ValueKey('category'),
                    label: 'Category',
                    selected: _category,
                    options: _categories,
                    onChanged: (id) => setState(() => _category = id),
                  ),
                  if (!_busy && (_buildings.isEmpty || _categories.isEmpty))
                    TextButton(
                      onPressed: () => _perform(_loadReferences),
                      child: const Text('Reload choices'),
                    ),
                  if (!_busy && _building != null && _rooms.isEmpty)
                    TextButton(
                      onPressed: () => _selectBuilding(_building),
                      child: const Text('Reload rooms'),
                    ),
                  TextFormField(
                    controller: _description,
                    maxLength: 2000,
                    minLines: 2,
                    maxLines: 4,
                    decoration: const InputDecoration(labelText: 'Description'),
                    validator: _requireText,
                    enabled: !_busy,
                  ),
                  OutlinedButton(
                    onPressed: _busy ? null : _pickPhoto,
                    child: const Text('Choose photo'),
                  ),
                  if (_photo != null) Text(_photo!.name),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: _busy ? null : _submit,
                    child: const Text('Submit request'),
                  ),
                ],
              ),
            ),
          if (_signedIn && _api.role == 'requester') ...[
            const Divider(height: 32),
            Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [Text('My requests', style: Theme.of(context).textTheme.titleLarge), IconButton(onPressed: _busy ? null : () => _perform(_loadInbox), icon: const Icon(Icons.refresh))]),
            if (_requests.isEmpty) const Text('No requests yet.') else ..._requests.map((item) => ListTile(title: Text(item.reference), subtitle: Text(item.description), trailing: Text(item.status))),
            const SizedBox(height: 12),
            Text('Notifications', style: Theme.of(context).textTheme.titleLarge),
            if (_notifications.isEmpty) const Text('No notifications.') else ..._notifications.map((item) => ListTile(title: Text(item.kind), subtitle: Text(item.reference), leading: Icon(item.read ? Icons.notifications_none : Icons.notifications_active))),
          ],
        ],
      ),
    ),
  );
}
