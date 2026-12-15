import 'dart:convert';

import 'package:fixora/fixora_api.dart';
import 'package:fixora/main.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

http.Response _json(Object value, [int status = 200]) =>
    http.Response(jsonEncode(value), status);

Future<void> _tapLabel(WidgetTester tester, String label) async {
  final target = find.text(label);
  await tester.ensureVisible(target);
  await tester.pumpAndSettle();
  await tester.tap(target);
  await tester.pumpAndSettle();
}

Future<void> _signIn(WidgetTester tester, String username) async {
  if (find.text('Get started').evaluate().isNotEmpty) {
    await _tapLabel(tester, 'Get started');
  }
  await tester.enterText(find.byType(TextFormField).first, username);
  await tester.enterText(find.byType(TextFormField).at(1), 'test-password');
  await _tapLabel(tester, 'Sign in');
}

void main() {
  for (final role in ['requester', 'technician']) {
    testWidgets('$role notification inbox has one pagination control', (
      tester,
    ) async {
      FlutterSecureStorage.setMockInitialValues({
        'fixora.session': jsonEncode({
          'access': 'existing',
          'refresh': 'refresh',
          'role': role,
          'userId': 8,
        }),
      });
      final api = FixoraApi(
        client: MockClient((request) async {
          if (!request.url.path.endsWith('notifications/')) {
            return _json({'results': []});
          }
          final next = request.url.queryParameters['page'] == '2';
          return _json({
            'count': 2,
            'next': next ? null : '?page=2',
            'results': [
              {
                'id': next ? 2 : 1,
                'kind': 'status',
                'reference': next ? 'second-notice' : 'first-notice',
                'request_title': next ? 'Broken light' : 'Leaking tap',
                'event_status': next ? 'completed' : 'under_review',
                'created_at': '2026-12-15T19:30:00Z',
              },
            ],
          });
        }),
      );
      addTearDown(api.dispose);
      await tester.pumpWidget(FixoraApp(api: api));
      await tester.pumpAndSettle();
      await tester.tap(
        find.descendant(
          of: find.byType(NavigationBar),
          matching: find.text(
            role == 'requester' ? 'Updates' : 'Notifications',
          ),
        ),
      );
      await tester.pumpAndSettle();
      final button = find.text('Load more notifications');
      expect(button, findsOneWidget);
      await tester.tap(button);
      await tester.pumpAndSettle();
      expect(find.text('Leaking tap'), findsOneWidget);
      expect(find.text('Broken light'), findsOneWidget);
      if (role == 'requester') {
        expect(find.text('Repair completed'), findsOneWidget);
        expect(find.text('Under review'), findsOneWidget);
        expect(find.textContaining('3:30 AM PHT'), findsNWidgets(2));
      }
      expect(button, findsNothing);
    });
  }

  testWidgets('Requester can open the sign-in form and sees required fields', (
    tester,
  ) async {
    FlutterSecureStorage.setMockInitialValues({});
    await tester.pumpWidget(const FixoraApp());
    await tester.pumpAndSettle();
    expect(find.text('Welcome to Fixora'), findsOneWidget);
    expect(find.bySemanticsLabel('Fixora logo'), findsOneWidget);
    await _tapLabel(tester, 'Get started');
    expect(find.bySemanticsLabel('Fixora logo'), findsOneWidget);
    await _tapLabel(tester, 'Sign in');
    expect(find.text('This field is required.'), findsNWidgets(2));
  });

  testWidgets(
    'a visitor registers then returns to sign-in with their username',
    (tester) async {
      FlutterSecureStorage.setMockInitialValues({});
      var registrations = 0;
      final api = FixoraApi(
        client: MockClient((request) async {
          expect(request.url.path, endsWith('auth/register/'));
          expect(request.method, 'POST');
          expect(jsonDecode(request.body), {
            'display_name': 'Campus Visitor',
            'username': 'campus.visitor',
            'password': 'test-password',
          });
          registrations++;
          return _json({
            'username': 'campus.visitor',
            'role': 'requester',
          }, 201);
        }),
      );
      addTearDown(api.dispose);
      await tester.pumpWidget(FixoraApp(api: api));
      await tester.pumpAndSettle();
      await _tapLabel(tester, 'Get started');
      await _tapLabel(tester, 'Create an account');
      final fields = find.byType(TextFormField);
      await tester.enterText(fields.at(0), 'Campus Visitor');
      await tester.enterText(fields.at(1), 'campus.visitor');
      await tester.enterText(fields.at(2), 'test-password');
      await tester.enterText(fields.at(3), 'wrong-password');
      await _tapLabel(tester, 'Create account');
      expect(find.text('Passwords must match.'), findsOneWidget);
      expect(registrations, 0);
      await tester.enterText(fields.at(3), 'test-password');
      await _tapLabel(tester, 'Create account');
      expect(registrations, 1);
      expect(
        find.text('Your account is ready. Sign in to continue.'),
        findsOneWidget,
      );
      expect(
        tester.widget<TextFormField>(fields.first).controller!.text,
        'campus.visitor',
      );
      expect(
        tester.widget<TextFormField>(fields.at(1)).controller!.text,
        isEmpty,
      );
    },
  );

  testWidgets(
    'offline sign-out resets technician navigation before another account signs in',
    (tester) async {
      FlutterSecureStorage.setMockInitialValues({});
      final api = FixoraApi(
        client: MockClient((request) async {
          final path = request.url.path;
          if (path.endsWith('login/')) {
            final technician =
                jsonDecode(request.body)['username'] == 'technician';
            return _json({
              'access': technician ? 'old-account' : 'new-account',
              'refresh': technician ? 'old-refresh' : 'new-refresh',
              'profile': {
                'role': technician ? 'technician' : 'requester',
                'id': technician ? 9 : 8,
              },
            });
          }
          if (path.endsWith('logout/')) throw http.ClientException('Offline');
          if (path.endsWith('/requests/') &&
              request.headers['Authorization'] == 'Bearer old-account') {
            return _json({
              'results': [
                {
                  'id': 10,
                  'reference': 'old-account-only',
                  'status': 'assigned',
                  'description': 'Private test request',
                },
              ],
            });
          }
          return _json({'results': [], 'next': null});
        }),
      );
      addTearDown(api.dispose);
      await tester.pumpWidget(FixoraApp(api: api));
      await tester.pumpAndSettle();
      await _signIn(tester, 'technician');
      await tester.tap(find.text('Tasks'));
      await tester.pumpAndSettle();
      expect(find.text('Private test request'), findsOneWidget);
      await tester.tap(find.text('Private test request'));
      await tester.pumpAndSettle();
      expect(find.text('Start work'), findsOneWidget);
      expect(find.text('Technician tasks'), findsNothing);
      await tester.tap(find.text('Assigned tasks'));
      await tester.pumpAndSettle();
      expect(find.text('Private test request'), findsOneWidget);
      await tester.tap(find.text('Profile'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Sign out'));
      await tester.pumpAndSettle();
      expect(find.text('Sign in'), findsOneWidget);
      expect(
        tester
            .widget<TextFormField>(find.byType(TextFormField).first)
            .controller!
            .text,
        isEmpty,
      );

      await _signIn(tester, 'requester');
      expect(find.text('New maintenance request'), findsOneWidget);
      await tester.drag(find.byType(ListView), const Offset(0, -400));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Add a photo'));
      await tester.pumpAndSettle();
      expect(find.text('Take a photo'), findsOneWidget);
      expect(find.text('Choose from gallery'), findsOneWidget);
      await tester.tapAt(const Offset(20, 20));
      await tester.pumpAndSettle();
      expect(find.text('Add a photo'), findsOneWidget);
      await tester.tap(find.text('My requests'));
      await tester.pumpAndSettle();
      expect(find.text('Private test request'), findsNothing);
      expect(find.text('No requests yet'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('a recovered submission is confirmed without another upload', (
    tester,
  ) async {
    await tester.binding.setSurfaceSize(const Size(800, 1000));
    addTearDown(() => tester.binding.setSurfaceSize(null));
    FlutterSecureStorage.setMockInitialValues({
      'fixora.session': jsonEncode({
        'access': 'existing',
        'refresh': 'refresh',
        'role': 'requester',
        'userId': 8,
      }),
      'fixora.pending_submission.8': 'test-submission-key',
    });
    var uploads = 0;
    final api = FixoraApi(
      client: MockClient((request) async {
        if (request.method == 'POST') uploads++;
        if (request.url.path.endsWith('submission/')) {
          expect(request.url.queryParameters['key'], 'test-submission-key');
          return _json({'reference': 'confirmed-test-reference'});
        }
        return _json({'results': [], 'next': null});
      }),
    );
    addTearDown(api.dispose);
    await tester.pumpWidget(FixoraApp(api: api));
    await tester.pumpAndSettle();
    final check = find.text('Check submission');
    await tester.ensureVisible(check);
    await tester.tap(check);
    await tester.pumpAndSettle();
    expect(find.text('Request submitted successfully.'), findsOneWidget);
    expect(
      tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
      0,
    );
    expect(uploads, 0);
    expect(
      await const FlutterSecureStorage().read(
        key: 'fixora.pending_submission.8',
      ),
      isNull,
    );
  });

  testWidgets(
    'failed notifications leave requests available and retry independently',
    (tester) async {
      FlutterSecureStorage.setMockInitialValues({
        'fixora.session': jsonEncode({
          'access': 'existing',
          'refresh': 'refresh',
          'role': 'requester',
          'userId': 8,
        }),
      });
      var requestLoads = 0;
      var notificationLoads = 0;
      final api = FixoraApi(
        client: MockClient((request) async {
          if (request.url.path.endsWith('notifications/')) {
            if (++notificationLoads == 1) {
              return _json({'detail': 'Updates unavailable'}, 503);
            }
            return _json({'results': []});
          }
          if (request.url.path.endsWith('requests/')) {
            requestLoads++;
            final isNext = request.url.queryParameters['page'] == '2';
            return _json({
              'count': 2,
              'next': isNext
                  ? null
                  : 'http://server.invalid/api/v1/requests/?page=2',
              'results': [
                {
                  'id': isNext ? 11 : 10,
                  'reference': isNext ? 'next-request' : 'available-request',
                  'status': 'submitted',
                  'description': isNext
                      ? 'Damaged ceiling tile'
                      : 'Loose door hinge',
                },
              ],
            });
          }
          return _json({'results': [], 'next': null});
        }),
      );
      addTearDown(api.dispose);
      await tester.pumpWidget(FixoraApp(api: api));
      await tester.pumpAndSettle();
      await tester.tap(find.text('My requests'));
      await tester.pumpAndSettle();
      expect(find.text('Loose door hinge'), findsOneWidget);
      await tester.tap(find.text('Load more requests'));
      await tester.pumpAndSettle();
      expect(find.text('Loose door hinge'), findsOneWidget);
      expect(find.text('Damaged ceiling tile'), findsOneWidget);
      expect(find.text('Load more requests'), findsNothing);
      expect(find.text('Updates unavailable'), findsNothing);
      await tester.tap(find.text('Updates'));
      await tester.pumpAndSettle();
      expect(find.text('Updates unavailable'), findsOneWidget);
      await tester.tap(find.text('Try again'));
      await tester.pumpAndSettle();
      expect(find.text('You are all caught up'), findsOneWidget);
      expect(notificationLoads, 2);
      expect(requestLoads, 2);
    },
  );
}
