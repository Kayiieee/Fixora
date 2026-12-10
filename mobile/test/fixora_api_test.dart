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
          if (path.endsWith('content/')) {
            return http.Response.bytes([1, 2, 3], 200);
          }
          return jsonResponse({'results': []});
        }),
      );
      addTearDown(api.dispose);

      await api.signIn('requester', 'test-password');
      final result = await Future.wait([
        api.notifications(),
        api.attachmentContent(10, 11),
      ]);
      expect(result[0], isEmpty);
      expect(result[1], [1, 2, 3]);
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
