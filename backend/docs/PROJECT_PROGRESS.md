# Project progress

Updated 2026-12-07. Phases 0–7 are complete. Phases 8–16 remain pending.

- [x] Inspect workspace, Git configuration and capstone brief.
- [x] Define roles, scope, workflow, risks and open decisions.
- [x] Draft the requested planning files and map requirements to acceptance checks.
- [x] Receive approval to proceed with the Phase 1 blueprint.
- [x] Inspect Python, Git, PostgreSQL, Flutter, Dart, Java and Android SDK.
- [x] Reuse the Django scaffold and local virtual environment. Verify pinned package imports and dependency consistency.
- [x] Configure environment-based Django settings and PostgreSQL driver settings, add the safe environment template and ignore rules, and document setup.
- [x] Run the Django system check and verify the anonymous admin redirect and ignore rules.
- [x] Verify a clean dependency installation and database-backed startup.
- [x] Run Flutter diagnostics and initialize the Android project in the approved sibling location.
- [x] Verify Flutter analysis and the starter widget test.
- [x] Build the Android debug APK with the Android toolchain.
- [x] Create and verify the private GitHub remote and publish the approved blueprint.
- [x] Define eleven domain entities, including the custom Django user, and apply initial PostgreSQL migrations.
- [x] Configure Django admin, seed synthetic data, and verify database integrity and persisted sample rows.
- [x] Implement administrator web sign-in, session logout and profile editing.
- [x] Implement mobile login, rotating refresh, logout and profile endpoints with scoped record queries.
- [x] Apply the mobile-session migration and pass 23 PostgreSQL tests.
- [x] Add building, room, category and technician directories with authenticated CRUD, scope, filters and pagination.
- [x] Verify preservation of history and revocation of technician sessions on deactivation.
- [x] Add requester request submission, editing, listing, protected photo evidence and status history.
- [x] Add the Flutter requester sign-in and request form with API-backed reference and photo selection.
- [x] Verify fresh PostgreSQL migrations, 36 backend tests, Flutter analysis and widget tests.
- [x] Complete a live physical Android submission through DRF and verify the record in PostgreSQL and Django admin.
- [x] Verify the uploaded photo exists in private media and the initial status history is persisted.
- [x] Implement and test the Phase 7 maintenance lifecycle: review, priority, assignment, technician work updates, completion evidence, requester acknowledgment and closure.
- [x] Add the Phase 8 administrator operations dashboard, request detail/history/audit screens, dispatch controls, searchable status queries and reporting view.
- [x] Publish the Phase 9 OpenAPI schema and Swagger UI, add a runnable Postman collection, and verify unauthenticated, documentation and schema contract behavior.
- [x] Consolidate the Phase 10 Flutter foundation with secure token storage, session restore, shared API role state, role-aware routing, theme and robust loading/error states.
- [x] Complete the Phase 11 requester mobile journey with request inbox, notification inbox/read state, and authenticated requester API support.
- [x] Complete the Phase 12 technician mobile workflow with assigned task list, start action, progress/completion note controls and required completion photo.
- [x] Add Phase 13 monitoring endpoints for pending, completed, workload, turnaround and audit reporting with administrator authorization and live-record tests.
- [x] Complete Phase 14 integration QA: Django checks, migration drift, full backend tests, Flutter analysis/tests, and Android debug build verification.

P00 and P01 passed document review and approval. Phase 2 verified a clean dependency install, Django startup against temporary PostgreSQL and the Flutter starter. Phase 3 completed A16. Initial migrations ran on the dedicated PostgreSQL 19 database and again on the fresh Django test database. A second local migrate found no pending changes, the migration drift check passed, and a query after restart verified three synthetic users, one building, two rooms and two categories. All 12 PostgreSQL tests passed after correcting an assertion to inspect the notification uniqueness constraint separately from indexes. A01–A15 remain scheduled for their owning phases.

Flutter Doctor reported Flutter 3.50.1, Dart 3.14.0 and Android SDK 36.0.0. The Android-only starter was generated in `../mobile`. Dependencies resolved, analysis reported no issues, one starter widget test passed, and `flutter build apk --debug` created the debug APK. Gradle installed Platform 36, NDK 28.2.13676358 and CMake 3.22.1 using licenses already present. Flutter Doctor's SDK command-line tools and license-status findings remain open for SDK management. Device installation and signed release verification are later-phase checks. The existing SQLite database is preserved and ignored.

The Phase 2 commit `d690558` was verified on `origin/develop` in [the private GitHub repository](https://github.com/Kayiieee/Fixora). Use `git log -1` and `git status --short --branch` for the current commit and upstream state.

Phase 4 verified A01 for the available routes and record-scoping queries. Phase 5 verified A02 with 31 passing PostgreSQL tests. Phase 6 backend verification passed on a fresh PostgreSQL cluster with 36 tests and migration drift checks. Flutter analysis and widget tests passed. On 2026-12-07, the physical Android device submitted reference `2dc3d3c2-0b1f-46fd-a2b4-578027503d45` through DRF. PostgreSQL contains the Submitted request for `phone-requester`, one normalized JPEG attachment in private media, and the initial Submitted status history. The request is available through the Django admin queryset.

The dedicated local PostgreSQL cluster is running for development. The first live transaction is complete. Phase 14 QA is complete: Django check passes, migration drift reports no changes, all 48 backend tests pass, Flutter analysis reports no issues, widget tests pass, and Gradle successfully produced `mobile/build/app/outputs/flutter-apk/app-debug.apk` after installing Android SDK platforms 34 and 35. Phase 15 is next.

Physical Android device is the primary mobile verification target: `V2520`, ADB serial `10AFAB0P76002S9`, Android 16/API 36. Build the APK with `--dart-define=FIXORA_API_URL=http://192.168.254.100:8126/api/v1/` and keep Django bound to `0.0.0.0:8126` on the same Wi-Fi network. The rebuilt APK was installed and launched successfully on this device on 2026-12-07.

For reliable USB testing, the current physical-device APK uses `--dart-define=FIXORA_API_URL=http://127.0.0.1:8126/api/v1/` with `adb reverse tcp:8126 tcp:8126`. Reapply the reverse rule after reconnecting the phone; the Django server must remain running on port 8126.
