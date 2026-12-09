import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';
import 'package:flutter_animate/flutter_animate.dart';
import 'package:image_picker/image_picker.dart';

import 'fixora_api.dart';

void main() => runApp(const FixoraApp());

class FixoraApp extends StatelessWidget {
  const FixoraApp({super.key});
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
      home: const RequestScreen(),
    );
  }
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
  final _workNote = TextEditingController();
  bool _signedIn = false;
  bool _busy = false;
  int _tab = 0;
  String? _error;
  String? _reference;
  int? _building;
  int? _room;
  int? _category;
  XFile? _photo;
  XFile? _completionPhoto;
  RequestSummary? _selectedTask;
  List<ReferenceOption> _buildings = [];
  List<ReferenceOption> _rooms = [];
  List<ReferenceOption> _categories = [];
  List<RequestSummary> _requests = [];
  List<NotificationItem> _notifications = [];

  @override
  void initState() {
    super.initState();
    _restore();
  }

  @override
  void dispose() {
    _username.dispose();
    _password.dispose();
    _description.dispose();
    _workNote.dispose();
    super.dispose();
  }

  Future<void> _restore() async {
    if (!await _api.restoreSession() || !mounted) return;
    setState(() => _signedIn = true);
    if (_api.role == 'requester') await _loadReferences();
    await _loadInbox();
  }

  Future<void> _loadInbox() async {
    final result = await Future.wait([_api.requests(), _api.notifications()]);
    if (mounted)
      setState(() {
        _requests = result[0] as List<RequestSummary>;
        _notifications = result[1] as List<NotificationItem>;
      });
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
      if (mounted) setState(() => _error = error.message);
    } on TimeoutException {
      if (mounted)
        setState(() => _error = 'The server took too long to respond.');
    } on PlatformException {
      if (mounted) setState(() => _error = 'Could not open the photo picker.');
    } on Exception {
      if (mounted) setState(() => _error = 'Could not connect to Fixora.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _signIn() => _perform(() async {
    if (!_form.currentState!.validate()) return;
    await _api.signIn(_username.text.trim(), _password.text);
    if (!mounted) return;
    setState(() => _signedIn = true);
    if (_api.role == 'requester') await _loadReferences();
    await _loadInbox();
  });

  Future<void> _loadReferences() async {
    final result = await Future.wait([
      _api.references('buildings/'),
      _api.references('categories/'),
    ]);
    if (mounted)
      setState(() {
        _buildings = result[0];
        _categories = result[1];
      });
  }

  Future<void> _chooseBuilding(int? value) async {
    setState(() {
      _building = value;
      _room = null;
      _rooms = [];
    });
    if (value != null) {
      final rooms = await _api.references(
        'buildings/' + value.toString() + '/rooms/',
      );
      if (mounted) setState(() => _rooms = rooms);
    }
  }

  Future<void> _pickPhoto() => _perform(() async {
    final photo = await ImagePicker().pickImage(source: ImageSource.gallery);
    if (mounted && photo != null) setState(() => _photo = photo);
  });

  Future<void> _submit() => _perform(() async {
    if (!_form.currentState!.validate()) return;
    if (_photo == null) throw const ApiError('Choose a photo of the issue.');
    final reference = await _api.submit(
      room: _room!,
      category: _category!,
      description: _description.text.trim(),
      photo: _photo!,
    );
    if (mounted) setState(() => _reference = reference);
  });

  String? _required(String? value) =>
      value == null || value.trim().isEmpty ? 'This field is required.' : null;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: _signedIn ? _appBar(context) : null,
    body: SafeArea(
      child: AnimatedSwitcher(
        duration: 350.ms,
        child: _signedIn ? _signedInView(context) : _login(context),
      ),
    ),
    bottomNavigationBar: _signedIn && _api.role == 'requester'
        ? NavigationBar(
            selectedIndex: _tab,
            onDestinationSelected: (value) => setState(() => _tab = value),
            destinations: const [
              NavigationDestination(
                icon: Icon(Icons.add_circle_outline),
                selectedIcon: Icon(Icons.add_circle),
                label: 'New request',
              ),
              NavigationDestination(
                icon: Icon(Icons.inbox_outlined),
                selectedIcon: Icon(Icons.inbox),
                label: 'My requests',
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
              NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
              NavigationDestination(icon: Icon(Icons.assignment_outlined), selectedIcon: Icon(Icons.assignment), label: 'Tasks'),
              NavigationDestination(icon: Icon(Icons.notifications_none), selectedIcon: Icon(Icons.notifications), label: 'Notifications'),
              NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Profile'),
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
        onPressed: _busy
            ? null
            : () => _perform(() async {
                await _api.signOut();
                if (mounted) setState(() => _signedIn = false);
              }),
        icon: const Icon(Icons.logout_rounded),
      ),
    ],
  );

  Widget _login(BuildContext context) => ListView(
    key: const ValueKey('login'),
    padding: const EdgeInsets.fromLTRB(24, 56, 24, 24),
    children: [
      CircleAvatar(
        radius: 32,
        backgroundColor: Theme.of(context).colorScheme.primary,
        child: const Icon(Icons.build_rounded, size: 34, color: Colors.white),
      ).animate().scale(duration: 450.ms, curve: Curves.easeOutBack),
      const SizedBox(height: 14),
      const Text(
        'Fixora',
        style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
      ),
      const SizedBox(height: 28),
      Text(
        'Welcome to Fixora',
        style: Theme.of(context).textTheme.headlineMedium
            ?.copyWith(fontWeight: FontWeight.w800),
      ).animate().fadeIn(duration: 400.ms),
      const SizedBox(height: 8),
      Text(
        'Report an issue and follow every step until it is fixed.',
        style: Theme.of(context).textTheme.bodyLarge,
      ),
      const SizedBox(height: 32),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Form(
            key: _form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Campus account',
                  style: Theme.of(context).textTheme.titleLarge
                      ?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 18),
                TextFormField(
                  controller: _username,
                  decoration: const InputDecoration(
                    labelText: 'Username',
                    prefixIcon: Icon(Icons.person_outline),
                  ),
                  validator: _required,
                ),
                const SizedBox(height: 12),
                TextFormField(
                  controller: _password,
                  obscureText: true,
                  decoration: const InputDecoration(
                    labelText: 'Password',
                    prefixIcon: Icon(Icons.lock_outline),
                  ),
                  validator: _required,
                ),
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: Text(
                      _error!,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ),
                const SizedBox(height: 20),
                FilledButton.icon(
                  onPressed: _busy ? null : _signIn,
                  icon: const Icon(Icons.arrow_forward_rounded),
                  label: const Text('Sign in'),
                ),
              ],
            ),
          ),
        ),
      ),
    ],
  );

  Widget _signedInView(BuildContext context) {
    if (_api.role == 'technician') return _technicianView(context);
    if (_api.role != 'requester')
      return _page([
        _empty(
          context,
          Icons.admin_panel_settings_outlined,
          'Administrator account',
          'Use the Fixora web dashboard for administrator actions.',
        ),
      ]);
    if (_tab == 1) return _requestsView(context);
    if (_tab == 2) return _updatesView(context);
    return _newRequestView(context);
  }

  Widget _technicianView(BuildContext context) {
    if (_tab == 2) return _technicianNotificationsView(context);
    if (_tab == 3) return _technicianProfileView(context);
    if (_tab == 0) return _technicianHomeView(context);
    return _technicianTasksView(context);
  }

  Widget _technicianHomeView(BuildContext context) => _page([
    Text('Technician home', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
    const SizedBox(height: 6),
    const Text('Your assigned maintenance work at a glance.'),
    const SizedBox(height: 20),
    Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${_requests.length}', style: Theme.of(context).textTheme.displaySmall?.copyWith(fontWeight: FontWeight.w800)),
      const Text('Assigned tasks'),
      const SizedBox(height: 14),
      FilledButton.icon(onPressed: () => setState(() => _tab = 1), icon: const Icon(Icons.assignment_outlined), label: const Text('Open tasks')),
    ]))),
    const SizedBox(height: 16),
    if (_notifications.isNotEmpty) Text('${_notifications.where((item) => !item.read).length} unread notifications', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
  ]);

  Widget _technicianTasksView(BuildContext context) => _page([
    Text('Technician tasks', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
    const Text('Assigned work from your queue'),
    if (_requests.isEmpty)
      _empty(context, Icons.assignment_outlined, 'No assigned tasks', 'Assigned requests will appear here.')
    else
      ..._requests.map((item) => Card(
        child: ListTile(
          leading: const CircleAvatar(child: Icon(Icons.build_outlined)),
          title: Text(item.reference, style: const TextStyle(fontWeight: FontWeight.w700)),
          subtitle: Text('${item.roomName} · ${item.categoryName}\n${item.description}', maxLines: 3, overflow: TextOverflow.ellipsis),
          trailing: Chip(label: Text(item.status.replaceAll('_', ' '))),
          selected: _selectedTask?.id == item.id,
          onTap: () => setState(() => _selectedTask = item),
        ),
      )),
    if (_selectedTask != null) ...[
      const SizedBox(height: 16),
      Text('Actions for ${_selectedTask!.reference}', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
      const SizedBox(height: 10),
      Text('${_selectedTask!.roomName} · ${_selectedTask!.categoryName} · Priority: ${_selectedTask!.priority}', style: Theme.of(context).textTheme.bodyMedium),
      const SizedBox(height: 8),
      Text(_selectedTask!.description),
      const SizedBox(height: 10),
      _evidenceGallery(_selectedTask!.id),
      const SizedBox(height: 10),
      _taskHistory(_selectedTask!.id),
      const SizedBox(height: 10),
      TextField(controller: _workNote, minLines: 2, maxLines: 4, decoration: const InputDecoration(labelText: 'Progress or completion note')),
      const SizedBox(height: 10),
      OutlinedButton.icon(
        onPressed: _busy ? null : () => _perform(() async {
          final photo = await ImagePicker().pickImage(source: ImageSource.gallery);
          if (mounted && photo != null) setState(() => _completionPhoto = photo);
        }),
        icon: const Icon(Icons.add_a_photo_outlined),
        label: Text(_completionPhoto == null ? 'Add completion photo' : _completionPhoto!.name),
      ),
      const SizedBox(height: 10),
      Wrap(spacing: 8, runSpacing: 8, children: [
        FilledButton.icon(
          onPressed: _busy ? null : () => _perform(() async {
            await _api.startRequest(_selectedTask!.id);
            await _loadInbox();
          }),
          icon: const Icon(Icons.play_arrow), label: const Text('Start work'),
        ),
        OutlinedButton.icon(
          onPressed: _busy || _workNote.text.trim().isEmpty ? null : () => _perform(() async {
            await _api.addProgress(_selectedTask!.id, _workNote.text.trim());
            _workNote.clear();
            await _loadInbox();
          }),
          icon: const Icon(Icons.note_add_outlined), label: const Text('Save progress'),
        ),
        FilledButton.icon(
          onPressed: _busy || _completionPhoto == null || _workNote.text.trim().isEmpty ? null : () => _perform(() async {
            await _api.completeRequest(_selectedTask!.id, _workNote.text.trim(), _completionPhoto!);
            _workNote.clear();
            _completionPhoto = null;
            await _loadInbox();
          }),
          icon: const Icon(Icons.check_circle_outline), label: const Text('Complete task'),
        ),
      ]),
    ],
    const SizedBox(height: 12),
    if (_notifications.isNotEmpty) ...[
      Text('Notifications', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
      ..._notifications.take(5).map((item) => ListTile(
        dense: true,
        leading: Icon(item.read ? Icons.notifications_none : Icons.notifications_active),
        title: Text(item.kind),
        subtitle: Text(item.reference),
        onTap: item.read ? null : () => _perform(() async { await _api.markNotificationRead(item.id); await _loadInbox(); }),
      )),
      const SizedBox(height: 8),
    ],
    OutlinedButton.icon(onPressed: _busy ? null : () => _perform(_loadInbox), icon: const Icon(Icons.refresh), label: const Text('Refresh assigned tasks')),
  ]);

  Widget _technicianNotificationsView(BuildContext context) => _page([
    Text('Notifications', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
    const SizedBox(height: 6),
    const Text('Assignment and request updates.'),
    const SizedBox(height: 18),
    if (_notifications.isEmpty) _empty(context, Icons.notifications_none, 'No notifications', 'New assignments and updates will appear here.'),
    ..._notifications.map((item) => Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: ListTile(
        leading: Icon(item.read ? Icons.notifications_none : Icons.notifications_active),
        title: Text(item.kind),
        subtitle: Text(item.reference),
        onTap: item.read ? null : () => _perform(() async { await _api.markNotificationRead(item.id); await _loadInbox(); }),
      ),
    )),
  ]);

  Widget _technicianProfileView(BuildContext context) => _page([
    Text('Profile', style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
    const SizedBox(height: 8),
    const Text('Manage your technician account.'),
    const SizedBox(height: 18),
    Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const Icon(Icons.person_outline, size: 48),
      const SizedBox(height: 12),
      OutlinedButton.icon(onPressed: _busy ? null : () => _perform(() => _showProfile(context)), icon: const Icon(Icons.edit_outlined), label: const Text('Edit profile')),
    ]))),
  ]);

  Widget _taskHistory(int requestId) => FutureBuilder<List<dynamic>>(
    future: _api.history(requestId),
    builder: (context, snapshot) {
      if (snapshot.connectionState == ConnectionState.waiting) return const LinearProgressIndicator();
      if (snapshot.hasError) return const Text('Work history could not be loaded.');
      final events = snapshot.data ?? const <dynamic>[];
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Status history', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          ...events.map((event) => Text('${event['from_status'] ?? 'New'} → ${event['to_status'] ?? 'Updated'} · ${event['created_at'] ?? ''}')),
        ],
      );
    },
  );

  Widget _page(List<Widget> children) => ListView(
    key: ValueKey(_tab),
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

  Widget _newRequestView(BuildContext context) {
    final form = Form(
      key: _form,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'New maintenance request',
            style: Theme.of(context).textTheme.titleLarge
                ?.copyWith(fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 18),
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
            decoration: const InputDecoration(
              labelText: 'Describe the issue',
              alignLabelWithHint: true,
            ),
            validator: _required,
          ),
          const SizedBox(height: 6),
          OutlinedButton.icon(
            onPressed: _busy ? null : _pickPhoto,
            icon: const Icon(Icons.add_a_photo_outlined),
            label: Text(
              _photo == null ? 'Add a photo' : _photo!.name,
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const SizedBox(height: 14),
          FilledButton.icon(
            onPressed: _busy ? null : _submit,
            icon: const Icon(Icons.send_rounded),
            label: const Text('Submit request'),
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
      _reference == null
          ? Card(
              child: Padding(padding: const EdgeInsets.all(20), child: form),
            )
          : _success(context),
    ]).animate().fadeIn(duration: 350.ms).slideY(begin: .04, end: 0);
  }

  Widget _dropdown(
    String label,
    int? selected,
    List<ReferenceOption> options,
    ValueChanged<int?> onChanged,
  ) => DropdownButtonFormField<int>(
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
    validator: (_) => selected == null ? 'Select a field.' : null,
  );

  Widget _success(BuildContext context) => Card(
    color: Theme.of(context).colorScheme.primaryContainer,
    child: Padding(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.check_circle_rounded,
            color: Theme.of(context).colorScheme.primary,
            size: 42,
          ),
          const SizedBox(height: 14),
          Text(
            'Request submitted',
            style: Theme.of(context).textTheme.titleLarge
                ?.copyWith(fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 6),
          const Text('Keep this reference for updates:'),
          const SizedBox(height: 4),
          SelectableText(
            _reference!,
            style: Theme.of(context).textTheme.headlineSmall
                ?.copyWith(fontWeight: FontWeight.w800),
          ),
          const SizedBox(height: 18),
          FilledButton(
            onPressed: () => setState(() {
              _reference = null;
              _description.clear();
              _photo = null;
            }),
            child: const Text('Create another request'),
          ),
        ],
      ),
    ),
  ).animate().scale(duration: 400.ms, curve: Curves.easeOutBack);

  Widget _requestsView(BuildContext context) => _page([
    Text(
      'My requests',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Follow the progress of your maintenance reports.'),
    const SizedBox(height: 18),
    if (_requests.isEmpty)
      _empty(
        context,
        Icons.inbox_outlined,
        'No requests yet',
        'Your submitted requests will appear here.',
      ),
    ..._requests.map((item) => _requestCard(context, item)),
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
        item.reference,
        style: const TextStyle(fontWeight: FontWeight.w700),
      ),
      subtitle: Text(
        item.description,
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

  Widget _updatesView(BuildContext context) => _page([
    Text(
      'Updates',
      style: Theme.of(context).textTheme.headlineSmall
          ?.copyWith(fontWeight: FontWeight.w800),
    ),
    const SizedBox(height: 6),
    const Text('Notifications about your requests.'),
    const SizedBox(height: 18),
    if (_notifications.isEmpty)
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
            item.kind,
            style: const TextStyle(fontWeight: FontWeight.w700),
          ),
          subtitle: Text(item.reference),
          onTap: item.read
              ? null
              : () => _perform(() async {
                  await _api.markNotificationRead(item.id);
                  await _loadInbox();
                }),
        ),
      ),
    ),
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
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (_) => ProfileDialog(
        initialName: '${profile['display_name'] ?? ''}',
        onSave: _api.updateProfile,
      ),
    );
  }

  Widget _evidenceGallery(int requestId) => FutureBuilder<List<AttachmentItem>>(
    future: _api.attachments(requestId),
    builder: (context, snapshot) {
      if (snapshot.connectionState == ConnectionState.waiting) {
        return const LinearProgressIndicator();
      }
      if (snapshot.hasError) {
        return const Text('Evidence could not be loaded.');
      }
      final items = snapshot.data ?? const <AttachmentItem>[];
      if (items.isEmpty) return const Text('No evidence photos available.');
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text('Evidence photos', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          SizedBox(
            height: 150,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: items.length,
              separatorBuilder: (_, _) => const SizedBox(width: 10),
              itemBuilder: (context, index) => FutureBuilder<Uint8List>(
                future: _api.attachmentContent(requestId, items[index].id),
                builder: (context, image) {
                  if (!image.hasData) return const SizedBox(width: 190, child: Center(child: CircularProgressIndicator()));
                  return ClipRRect(
                    borderRadius: BorderRadius.circular(16),
                    child: Image.memory(image.data!, width: 190, height: 150, fit: BoxFit.cover, semanticLabel: '${items[index].purpose} evidence'),
                  );
                },
              ),
            ),
          ),
        ],
      );
    },
  );

  Future<void> _showRequest(BuildContext context, RequestSummary item) =>
      showModalBottomSheet<void>(
        context: context,
        showDragHandle: true,
        isScrollControlled: true,
        builder: (context) => FutureBuilder<List<dynamic>>(
        future: _api.history(item.id),
        builder: (context, AsyncSnapshot<List<dynamic>> snapshot) => Padding(
          padding: const EdgeInsets.fromLTRB(22, 4, 22, 28),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                item.reference,
                style: Theme.of(context).textTheme.titleLarge
                    ?.copyWith(fontWeight: FontWeight.w800),
              ),
              const SizedBox(height: 12),
              Chip(label: Text(item.status.replaceAll('_', ' '))),
              const SizedBox(height: 16),
              Text(
                item.description,
                style: Theme.of(context).textTheme.bodyLarge,
              ),
              const SizedBox(height: 14),
              _evidenceGallery(item.id),
              const SizedBox(height: 14),
              Text('Status timeline', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
              const SizedBox(height: 6),
              if (snapshot.connectionState == ConnectionState.waiting)
                const LinearProgressIndicator()
              else if (snapshot.hasError)
                const Text('Timeline could not be loaded.')
              else
              if (snapshot.data case final events? when events.isNotEmpty)
                for (final rawEvent in events)
                  if (rawEvent is Map<String, dynamic>)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 3),
                      child: Text('${rawEvent['to_status'] ?? rawEvent['status'] ?? 'Update'} · ${rawEvent['created_at'] ?? ''}'),
                    )
              else
                const Text('No timeline entries yet.'),
              if (item.status == 'completed') ...[
                const SizedBox(height: 12),
                FilledButton.icon(
                  onPressed: _busy ? null : () => _perform(() async {
                    await _api.acknowledge(item.id);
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
                  onPressed: _busy ? null : () async {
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
        ),
      );

  Future<void> _editRequest(RequestSummary item) async {
    await showDialog<void>(
      context: context,
      builder: (_) => EditRequestDialog(
        initialDescription: item.description,
        onSave: (description) => _api.updateRequest(item.id, description: description),
      ),
    );
    await _loadInbox();
  }
}

class ProfileDialog extends StatefulWidget {
  const ProfileDialog({required this.initialName, required this.onSave, super.key});
  final String initialName;
  final Future<void> Function(String) onSave;

  @override
  State<ProfileDialog> createState() => _ProfileDialogState();
}

class _ProfileDialogState extends State<ProfileDialog> {
  late final TextEditingController _controller = TextEditingController(text: widget.initialName);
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
    setState(() { _saving = true; _error = null; });
    try {
      await widget.onSave(value);
      if (mounted) Navigator.pop(context);
    } on ApiError catch (error) {
      if (mounted) setState(() { _saving = false; _error = error.message; });
    } on Exception {
      if (mounted) setState(() { _saving = false; _error = 'Could not save the profile.'; });
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Profile'),
    content: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        TextField(controller: _controller, decoration: const InputDecoration(labelText: 'Display name')),
        if (_error != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      ],
    ),
    actions: [
      TextButton(onPressed: _saving ? null : () => Navigator.pop(context), child: const Text('Cancel')),
      FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Saving...' : 'Save')),
    ],
  );
}

class EditRequestDialog extends StatefulWidget {
  const EditRequestDialog({required this.initialDescription, required this.onSave, super.key});
  final String initialDescription;
  final Future<void> Function(String) onSave;

  @override
  State<EditRequestDialog> createState() => _EditRequestDialogState();
}

class _EditRequestDialogState extends State<EditRequestDialog> {
  late final TextEditingController _controller = TextEditingController(text: widget.initialDescription);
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
    setState(() { _saving = true; _error = null; });
    try {
      await widget.onSave(value);
      if (mounted) Navigator.pop(context);
    } on ApiError catch (error) {
      if (mounted) setState(() { _saving = false; _error = error.message; });
    } on Exception {
      if (mounted) setState(() { _saving = false; _error = 'Could not save the request.'; });
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
    title: const Text('Edit request'),
    content: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        TextField(controller: _controller, minLines: 3, maxLines: 6, maxLength: 2000, decoration: const InputDecoration(labelText: 'Description')),
        if (_error != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      ],
    ),
    actions: [
      TextButton(onPressed: _saving ? null : () => Navigator.pop(context), child: const Text('Cancel')),
      FilledButton(onPressed: _saving ? null : _save, child: Text(_saving ? 'Saving...' : 'Save changes')),
    ],
  );
}
