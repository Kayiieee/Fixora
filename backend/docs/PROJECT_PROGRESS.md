# Project progress

Updated 2026-12-01. Phases 0–5 are complete. Phase 6 is next and awaits direction. Phases 7–16 are pending.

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

P00 and P01 passed document review and approval. Phase 2 verified a clean dependency install, Django startup against temporary PostgreSQL and the Flutter starter. Phase 3 completed A16. Initial migrations ran on the dedicated PostgreSQL 19 database and again on the fresh Django test database. A second local migrate found no pending changes, the migration drift check passed, and a query after restart verified three synthetic users, one building, two rooms and two categories. All 12 PostgreSQL tests passed after correcting an assertion to inspect the notification uniqueness constraint separately from indexes. A01–A15 remain scheduled for their owning phases.

Flutter Doctor reported Flutter 3.50.1, Dart 3.14.0 and Android SDK 36.0.0. The Android-only starter was generated in `../mobile`. Dependencies resolved, analysis reported no issues, one starter widget test passed, and `flutter build apk --debug` created the debug APK. Gradle installed Platform 36, NDK 28.2.13676358 and CMake 3.22.1 using licenses already present. Flutter Doctor's SDK command-line tools and license-status findings remain open for SDK management. Device installation and signed release verification are later-phase checks. The existing SQLite database is preserved and ignored.

The Phase 2 commit `d690558` was verified on `origin/develop` in [the private GitHub repository](https://github.com/Kayiieee/Fixora). Use `git log -1` and `git status --short --branch` for the current commit and upstream state.

Phase 4 verified A01 for the available routes and record-scoping queries. Phase 5 verified A02 with 31 passing PostgreSQL tests in the full suite. The suite covered administrator-only writes, scoped lookups, duplicate room codes, filters, pagination, deactivation and history preservation. The migration drift check found no changes. The local PostgreSQL cluster remained running after the earlier pgAdmin check. Phase 6 adds request submission, evidence and the first Android-to-web transaction.
