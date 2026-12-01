# Testing and acceptance plan

Use synthetic accounts for two requesters, two technicians and an administrator, and PostgreSQL for migration, authorization and transaction integration tests. Use Django/DRF tests for server behavior, Flutter analysis and widget/integration tests for navigation and UI states, Postman or equivalent for real HTTP, and an emulator plus a physical Android device for release verification when available. Record build revision, environment, steps, expected and observed results, result status and defect references.

| Check | Scenario and pass evidence |
| --- | --- |
| A01 | Sign in/out by role, update permitted profile fields, and verify logged-out and expired session/token behavior. Deny cross-owner and cross-technician list/detail/media and mutation access, and deny non-admin privileged operations. |
| A02 | Admin manages and deactivates references and technicians, filters and paginates values. Reject duplicate room codes within a building and preserve historical references. |
| A03 | Android requester submits a valid image and concern, gets unique reference and sees it in own list and Django web from PostgreSQL. Verify Submitted history and eligible edit. Reject invalid location/category, missing fields, invalid image and unauthorized edit. |
| A04 | Admin reviews, sets priority and assigns an active technician. Confirm history and workload, and deny out-of-sequence operations and protected field updates. Competing assignments yield one committed assignment. |
| A05 | Assigned technician starts and completes with notes and evidence, and sees task history. Verify media retrieval rights and reject missing work evidence and invalid image files. |
| A06 | Owner acknowledges once, admin closes per approved policy, newer state prevents stale edits. Force a persistence failure in a test and verify no partial status, audit or notification writes. |
| A07 | Admin reaches every required web screen, manages users/reference data and dispatches work. Verify keyboard navigation, readable responsive screens, authentication and database-backed counts. |
| A08 | OpenAPI and collection cover success, bad input, no auth, forbidden, not found, conflict, pagination, filters and private media outcomes. |
| A09 | Flutter analyzer and shared widget tests pass. Verify role routing, secure credential handling, login/logout, expiration, and loading/empty/offline/error states across screen sizes. |
| A10 | Requester uses actual API for submit, eligible edit, history, timeline, notifications, profile and acknowledgment, with readable input errors and progress states. |
| A11 | Technician accesses only assigned tasks and retrieves priority, progress, completion evidence, history, notifications and profile via API. |
| A12 | Fixture with known timestamps and assignments yields exact pending, completed, workload and turnaround results. Audit actor/timestamp and recipient read/unread state match each event. |
| A13 | Demonstrate requester login and photo submission → DRF validation → PostgreSQL write → web review and assignment → Flutter technician start and completion with evidence → requester sees and acknowledges → approved closure. Verify both clients, audit, notifications and report changes. Record all unit, functional, authorization, integrity, upload, UI and integration results. |
| A14 | Install signed APK on Android, authenticate against deployed HTTPS, and complete smoke workflow. Verify database and private media persist across a restart. Confirm backup restore and safe production settings. |
| A15 | Audit final checklist, traceability, report, manuscript, guides, GitHub source, tag and live demo deliverables. |
| A16 | Phase 2 verifies the documented toolchain, safe environment configuration, fresh Python dependency installation, Django startup against PostgreSQL, Flutter starter analysis and tests, Android debug build, and GitHub connectivity. Phase 3 applies migrations to fresh PostgreSQL, queries synthetic fixtures, and verifies keys, constraints and indexes. |
| P00 | Verify brief and master instructions were analyzed, workspace and Git observed, approval questions and risks documented. |
| P01 | Verify all 14 documents, internal links, requirements IDs, diagrams, phase coverage and approval state. |

Application tests are not executed during Phases 0–1 because application implementation has yet to begin.
