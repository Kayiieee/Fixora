# Decision log

| ID | Status | Decision and rationale |
| --- | --- | --- |
| D01 | Required | Keep Django, DRF, PostgreSQL, Flutter Android and Django templates to meet the capstone stack. |
| D02 | Blueprint approved | Use one modular Django application with shared workflow rules, Bootstrap for web, and one Flutter app with role-based routes. |
| D03 | Adopted for Phase 4 | Use Django browser sessions and opaque bearer tokens for DRF. Store token digests, rotate both on refresh, and revoke the current pair on logout. Access lasts up to 15 minutes and the whole mobile session up to seven days. Flutter secure storage is implemented with the mobile client. |
| D04 | Proposed | Owner edits only Submitted cases. Administrator closes after owner acknowledgment. Keep workflow linear with one active assignment. |
| D05 | Proposed | Admin provisions accounts. Require room and submission image. Allow submission photo as before evidence and require an after photo and work summary at completion. |
| D06 | Proposed | Use Low, Normal, High and Urgent priorities. Turnaround measures submission to completion. Confirm campus timezone and retention. |
| D07 | Adopted | Use develop for routine development and reserve main for stable releases. The student authorized creating the private Fixora GitHub repository. |
| D08 | Open | Confirm host, APK distribution and submission conventions. Sibling Flutter setup and parent Git operations used approved workspace access. |
| D09 | Adopted for Phase 2 | Reuse the checked Python 3.14 virtual environment and existing dependency pins. Track Flutter and Dart versions from the installed SDK and verify Android toolchain compatibility before declaring setup complete. |
| D10 | Adopted for Phase 2 | Read Django settings from local environment and target PostgreSQL. Defer first migration until the custom user is defined in Phase 3. Preserve the pre-existing SQLite artifact. |
| D11 | Adopted for Phase 3 | Extend Django's username-based user model, keep Fixora roles separate from Django staff permissions, and generate UUID request references. |
| D12 | Adopted for Phase 3 | Keep the local PostgreSQL cluster and credentials ignored. Seed password-disabled synthetic users in development. Restrict workflow records to inspection through the built-in admin. |
| D13 | Adopted for Phase 5 | Directory deletion deactivates records. Room buildings and technician usernames stay fixed after creation. The Phase 5 user directory is limited to technician accounts without system privileges. |
| D14 | Adopted for Phase 6 | Request photos are normalized to JPEG, stripped of metadata and stored under private media paths. Request edits are limited to the owner while Submitted. The live physical Android transaction passed on 2026-12-07. |
| D15 | Adopted for Phase 7 | Expose explicit lifecycle actions instead of allowing arbitrary status writes. Enforce one active technician assignment, require a completion note and after photo, require requester acknowledgment before closure, and record audit/history/notification side effects atomically. |
| D16 | Adopted for Phase 8 | Provide a separate administrator operations surface over session-authenticated web views. Dashboard counts and reports query live records; request detail reuses workflow services so web actions retain the same authorization and transaction rules. |
| D17 | Adopted for Phase 9 | Publish the versioned DRF contract through drf-spectacular at `/api/v1/schema/` and `/api/v1/docs/`, and keep a Postman collection parameterized by base URL and bearer token. |
| D18 | Adopted for Phase 10 | Store mobile access and refresh credentials only in platform secure storage, restore them on startup, and route by the server-provided role. Keep the existing requester submission flow intact while technician and administrator mobile screens are delivered in later phases. |
| D19 | Adopted for Phase 11 | Notifications are exposed as a recipient-scoped paginated inbox with idempotent read actions. Requester mobile refreshes requests and notifications together after sign-in and keeps server authorization as the source of truth. |
| D20 | Adopted for Phase 12 | Technician mobile uses the same request endpoints and server workflow actions as web operations. Completion remains blocked until the server accepts a work note and normalized evidence photo; task visibility stays assignment-scoped. |
| D21 | Adopted for Phase 13 | Reports are read-only administrator API views over live records. Pending includes Submitted through In Progress; completed includes Completed and Closed; turnaround is unavailable rather than zero when no completion records exist. |
| D22 | Adopted for Phase 14 | Treat migration drift, Django checks, backend tests, Flutter analysis/tests and a debug APK build as the integration gate before deployment work. All gates passed; existing OpenAPI generator warnings for custom APIViews are non-blocking and remain documented for later schema refinement. |
| D23 | Adopted for UI polish | Use a restrained teal Fixora palette, soft neutral background, rounded surfaces and clear status chips across web and mobile. Apply shared foundations before screen-specific redesigns. |
| D24 | Adopted for mobile onboarding | Allow visitors and other members of the public to register as requesters without a campus identifier or approval. The server assigns the requester role. Staff account provisioning follows the existing administrator workflow. |

See [project analysis](PROJECT_ANALYSIS.md) for the approval questions.
