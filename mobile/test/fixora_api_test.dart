import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:fixora/fixora_api.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:image_picker/image_picker.dart';

http.Response jsonResponse(Object value, [int status = 200]) =>
    http.Response(jsonEncode(value), status);

http.Response credentials() => jsonResponse({
  'access': 'access-first',
  'refresh': 'refresh-first',
  'profile': {'role': 'requester', 'id': 4},
});

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => FlutterSecureStorage.setMockInitialValues({}));

  test('a saved draft and photo restore only for their requester', () async {
    final folder = await Directory.systemTemp.createTemp('fixora-draft-test');
    addTearDown(() async {
      await for (final file in folder.list()) {
        await file.delete();
      }
      await folder.delete();
    });
    final source = File('${folder.path}${Platform.pathSeparator}issue.jpg');
    await source.writeAsBytes([1, 2, 3]);
    var account = 4;
    final client = MockClient((request) async {
      if (request.url.path.endsWith('login/')) {
        return jsonResponse({
          'access': 'access-$account',
          'refresh': 'refresh-$account',
          'profile': {'role': 'requester', 'id': account},
        });
      }
      expect(request.url.path, endsWith('logout/'));
      return http.Response('', 204);
    });
    final api = FixoraApi(client: client, draftDirectory: () async => folder);
    addTearDown(api.dispose);
    await api.signIn('first', 'password');
    await api.saveDraft((
      building: 1,
      room: 2,
      category: 3,
      description: 'Leaking faucet',
      photo: XFile(source.path),
    ));
    await api.saveDraft((
      building: 1,
      room: 2,
      category: 3,
      description: 'Exact submission contents',
      photo: XFile(source.path),
    ), submission: true);
    final submissionKey = await api.rememberSubmission();
    await api.rememberPhotoTarget(12);
    await source.delete();
    await api.signOut();
    account = 5;
    await api.signIn('second', 'password');
    expect(await api.loadDraft(), isNull);
    expect(await api.loadDraft(submission: true), isNull);
    expect(await api.pendingSubmission(), isNull);
    expect(await api.takePhotoTarget(), isNull);
    await api.signOut();
    account = 4;
    await api.signIn('first', 'password');
    final restored = (await api.loadDraft())!;
    expect(restored.description, 'Leaking faucet');
    expect(await api.pendingSubmission(), submissionKey);
    final snapshot = (await api.loadDraft(submission: true))!;
    expect(snapshot.description, 'Exact submission contents');
    expect(await snapshot.photo!.readAsBytes(), [1, 2, 3]);
    expect((await api.takePhotoTarget())?.task, 12);
    expect(await api.takePhotoTarget(), isNull);
    expect(restored.room, 2);
    expect(restored.photo!.name, endsWith('.jpg'));
    expect(await restored.photo!.readAsBytes(), [1, 2, 3]);
    await api.saveDraft(restored);
    expect(await (await api.loadDraft())!.photo!.readAsBytes(), [1, 2, 3]);
    await api.saveDraft(null);
    await api.saveDraft(null, submission: true);
    await api.forgetSubmission(submissionKey);
    expect(await api.loadDraft(), isNull);
    expect(await folder.list().toList(), isEmpty);
  });

  test(
    'parallel 401s share one refresh across JSON and image requests',
    () async {
      var refreshCount = 0;
      final sentWithOldToken = Completer<void>();
      var initialRequests = 0;
      final api = FixoraApi(
        client: MockClient((request) async {
          final path = request.url.path;
          if (path.endsWith('login/')) return credentials();
          if (path.endsWith('refresh/')) {
            refreshCount++;
            await sentWithOldToken.future;
            return jsonResponse({
              'access': 'access-next',
              'refresh': 'refresh-next',
            });
          }
          if (request.headers['Authorization'] == 'Bearer access-first') {
            if (++initialRequests == 2) sentWithOldToken.complete();
            return jsonResponse({'detail': 'Expired'}, 401);
          }
          expect(request.headers['Authorization'], 'Bearer access-next');
          if (path.endsWith('preview/')) {
            return http.Response.bytes([1, 2, 3], 200);
          }
          expect(path, endsWith('notifications/'));
          expect(request.url.queryParameters['page'], '2');
          return jsonResponse({'count': 42, 'next': '?page=3', 'results': []});
        }),
      );
      addTearDown(api.dispose);

      await api.signIn('requester', 'test-password');
      final (notifications, preview) = await (
        api.notifications(page: 2),
        api.attachmentContent(10, 11, preview: true),
      ).wait;
      expect(notifications.items, isEmpty);
      expect(notifications.total, 42);
      expect(notifications.nextPage, 3);
      expect(preview, [1, 2, 3]);
      expect(refreshCount, 1);
    },
  );

  test('transient refresh failure keeps the session until rejection', () async {
    var refreshes = 0;
    final api = FixoraApi(
      client: MockClient((request) async {
        final path = request.url.path;
        if (path.endsWith('login/')) return credentials();
        if (path.endsWith('refresh/') && ++refreshes == 1) {
          throw http.ClientException('Offline');
        }
        return jsonResponse({'detail': 'Expired'}, 401);
      }),
    );
    addTearDown(api.dispose);
    await api.signIn('requester', 'test-password');
    await expectLater(api.requests(), throwsA(isA<http.ClientException>()));
    expect(api.signedIn, isTrue);
    await expectLater(api.requests(), throwsA(isA<SessionExpired>()));
    expect(api.signedIn, isFalse);
    expect(await api.restoreSession(), isFalse);
  });

  test(
    'logout invalidates a late refresh and clears stored credentials offline',
    () async {
      final refreshStarted = Completer<void>();
      final refreshResult = Completer<http.Response>();
      final api = FixoraApi(
        client: MockClient((request) async {
          final path = request.url.path;
          if (path.endsWith('login/')) return credentials();
          if (path.endsWith('refresh/')) {
            refreshStarted.complete();
            return refreshResult.future;
          }
          if (path.endsWith('logout/')) throw http.ClientException('Offline');
          return jsonResponse({'detail': 'Expired'}, 401);
        }),
      );
      addTearDown(api.dispose);
      await api.signIn('requester', 'test-password');
      final requesting = api.requests();
      final failure = expectLater(requesting, throwsA(isA<SessionExpired>()));
      await refreshStarted.future;
      await api.signOut();
      expect(api.signedIn, isFalse);
      refreshResult.complete(
        jsonResponse({'access': 'late', 'refresh': 'late-refresh'}),
      );
      await failure;
      expect(await api.restoreSession(), isFalse);
    },
  );

  test('multipart refresh preserves the submission key and checks ambiguous writes', () async {
    final folder = await Directory.systemTemp.createTemp('fixora-upload-test');
    addTearDown(() => folder.delete(recursive: true));
    final file = await File('${folder.path}/sample.jpg')
        .writeAsBytes([1, 2, 3]);
    final headers = <String?>[];
    var uploads = 0;
    final api = FixoraApi(
      client: MockClient((request) async {
        final path = request.url.path;
        if (path.endsWith('login/')) return credentials();
        if (path.endsWith('refresh/')) {
          return jsonResponse({
            'access': 'access-next',
            'refresh': 'refresh-next',
          });
        }
        if (path.endsWith('submission/')) {
          expect(request.url.queryParameters['key'], headers.first);
          return jsonResponse({'reference': 'confirmed-reference'});
        }
        expect(request.method, 'POST');
        headers.add(request.headers['Idempotency-Key']);
        expect(request.body, contains('sample.jpg'));
        if (++uploads == 1) return jsonResponse({'detail': 'Expired'}, 401);
        throw http.ClientException('Connection was lost after the upload');
      }),
    );
    addTearDown(api.dispose);
    await api.signIn('requester', 'test-password');
    final key = await api.rememberSubmission();
    await expectLater(
      api.submit(
        room: 1,
        category: 2,
        description: 'Ceiling light',
        photo: XFile(file.path),
        submissionKey: key,
      ),
      throwsA(isA<SubmissionUnconfirmed>()),
    );
    expect(headers, [key, key]);
    expect(await api.pendingSubmission(), key);
    expect(await api.submissionReference(key), 'confirmed-reference');
    await api.forgetSubmission(key);
    expect(await api.pendingSubmission(), isNull);
  });
}
