# Changelog

## UI polish foundation

- Added shared Fixora web visual tokens for modern spacing, surfaces, typography, controls and status styling.
- Upgraded the Flutter app to a cohesive Material 3 teal theme with polished inputs, cards and app-bar treatment.

## Phase 8

- Added administrator operations dashboard, searchable request queue and responsive request detail screen.
- Added web controls for review, priority, technician assignment and closure through shared workflow services.
- Added status history, audit trail, active workload and turnaround reporting views.

## Phase 9

- Added OpenAPI schema and Swagger UI routes for the versioned API.
- Added a Postman collection and contract tests for schema, docs and authentication outcomes.

## Phase 10

- Added Flutter secure credential storage and session restoration.
- Added shared role state and role-aware workspace routing foundation.
- Added the secure-storage dependency and retained loading, timeout, offline and API error states.

## Phase 11

- Added requester request and notification inbox support to the Flutter client.
- Added authenticated, recipient-scoped notification list and read endpoints.

## Phase 12

- Added technician task list and role-specific mobile workspace.
- Added start-work, progress note and completion evidence actions using shared workflow APIs.

## Phase 13

- Added administrator monitoring endpoints for pending, completed, workload, turnaround and audit reports.
- Added live-record authorization and report cross-check tests.

## Phase 14

- Completed integration QA across Django, PostgreSQL migrations, Flutter analysis/tests and Android packaging.

## 2026-12-07 — Phase 6 live transaction verified

- Verified a physical Android submission through DRF and PostgreSQL.
- Confirmed the private normalized photo, initial status history and Django admin visibility for reference `2dc3d3c2-0b1f-46fd-a2b4-578027503d45`.

## 2026-12-07 — Phase 6 request submission

- Added authenticated request submission, editing, pagination, status history and private photo evidence.
- Added a requester Flutter form with sign-in, reference selection, gallery photo selection and submission confirmation.
- Verified 36 backend tests, fresh PostgreSQL migrations, Flutter analysis and widget tests.

## 2026-12-01 — Phase 5 facility and technician management

- Added paginated building, room, category and technician directory APIs.
- Scoped reference visibility by role and assignment and enforced administrator-only writes.
- Preserved historical references during deactivation and revoked deactivated technicians' mobile sessions.

## 2026-12-01 — Phase 4 authentication and authorization

- Added administrator browser sessions and CSRF-protected profile updates.
- Added mobile bearer login, token rotation, revocation and own-profile access.
- Added role and record scoping helpers and verified 23 tests on PostgreSQL.

## 2026-12-01 — Phase 3 database foundation

- Added the custom Django user and PostgreSQL models for facilities, maintenance, audit and notifications.
- Migrated the dedicated local Fixora database, configured Django admin and seeded synthetic data.
- Verified persisted demo data, migration consistency, constraints and indexes with 12 passing PostgreSQL tests.

## 2026-12-01 — Phase 2 development environment setup

- Received blueprint approval and verified installed development tools and Python package consistency.
- Configured Django environment settings and PostgreSQL connection parameters, added ignore rules and a safe environment example, and documented setup.
- Verified a fresh backend dependency install and startup with temporary PostgreSQL. Analyzed and tested the Flutter starter and built its debug APK.
- Created the private GitHub repository and verified the approved blueprint on remote develop.

## 2026-12-01 — Phase 0 discovery and Phase 1 draft

- Analyzed the capstone brief, existing Django scaffold and Git configuration.
- Drafted requirements, use cases, workflow, permissions, architecture, PostgreSQL design, API and interface specifications.
- Added the phased roadmap, acceptance and traceability matrices, deployment plan, risks and approval questions.
