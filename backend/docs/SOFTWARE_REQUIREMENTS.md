# Software requirements specification

The capstone brief and master instructions are the sources. Requirement IDs link to [traceability](REQUIREMENTS_TRACEABILITY.md). Proposed policy defaults require approval.

| ID | Required behavior |
| --- | --- |
| F01 | Three roles, sign-in/out, profiles, account management, session/token lifecycle, and server-enforced role and record access. |
| F02 | Administrators manage buildings, rooms, categories, and technician accounts. Reference data supports relevant search, filters and pagination. |
| F03 | Requesters submit categorized descriptions and evidence for a building/room, receive a unique reference, list and track own requests, and edit eligible pending records. |
| F04 | Administrators review requests, set priority, assign technicians, and see workload. |
| F05 | Assigned technicians see priority, start work, record notes and progress, upload before/after evidence as required, complete work and view completed history. |
| F06 | Enforce Submitted → Under Review → Assigned → In Progress → Completed → Closed with requester acknowledgment, timestamped history and atomic writes. |
| F07 | Provide recipient-specific in-app assignment/status notifications with read state. |
| F08 | Administrative dashboard, history, audit logs and reports for pending work, completed work, workload and turnaround use actual records. |
| F09 | Provide dedicated responsive Django administrator pages and one Android app with separate requester and technician navigation, using persisted data. |
| N01 | Use the required stack, normalized PostgreSQL constraints and repeatable migrations, modular code and safe credentials/configuration. |
| N02 | Apply hashed passwords, HTTPS, CSRF for web, secure mobile credential storage, protected uploads, server validation, and authorization for all resources. |
| N03 | Provide versioned DRF CRUD and workflow endpoints with validation, consistent errors, suitable status codes, filters/pagination where useful, Swagger and API test collection. |
| N04 | Provide accessible contrast, readable layouts, actionable validation and loading, empty, error and offline views in relevant flows. |
| N05 | Verify unit, functional, integration, record authorization, integrity, validation, upload, usability and Android behavior. Record actual results and critical defect resolution. |
| N06 | Deliver reachable production backend, production PostgreSQL, persistent protected media, HTTPS and a verified signed Android APK. |
| N07 | Maintain Git/GitHub history, design and test evidence, manuscript, guides, source, release tag and live demonstration. |

## Permissions matrix

| Operation | Requester | Maintenance administrator | Technician |
| --- | --- | --- | --- |
| Own profile and sign-out | Yes | Yes | Yes |
| Manage users and facility data | Read active references | Manage | Read references relevant to work |
| Submit or edit eligible request | Own | Review all | — |
| Read request, timeline and authorized photos | Own | All in maintenance scope | Assigned only |
| Review, prioritize and assign | — | Yes | — |
| Start, update and complete work | — | View | Assigned only |
| Acknowledge / close | Acknowledge own completed request | Close after acknowledgment, proposed | — |
| Notifications | Own | Own, if generated | Own |
| Reports and administrative audit | — | Yes | — |

## Essential use cases

```mermaid
flowchart LR
    R[Requester] --> A[Submit, track, edit, acknowledge]
    M[Maintenance administrator] --> B[Manage references, review, assign, close, report]
    T[Technician] --> C[View assigned work, update, complete]
    R & M & T --> D[Sign in and manage own profile]
```

| Use case | Preconditions and successful outcome | Alternate outcome |
| --- | --- | --- |
| Submit request | Active requester selects an active campus location and category, enters description, adds evidence and receives a Submitted reference and history entry. | Invalid fields or photo return corrective errors. |
| Dispatch work | Admin reviews Submitted record, sets priority, selects active technician and assigns Under Review record. Technician receives notification. | Stale status or invalid technician leaves record unchanged. |
| Perform repair | Assigned technician starts, records work, attaches evidence and completes. Requester sees updated status. | Missing evidence or stale assignment blocks completion. |
| Confirm resolution | Owner acknowledges Completed case. Admin closes when the approved condition is met. | Duplicate acknowledgment leaves one confirmation. |
| Review operations | Admin opens dashboard, filters reports and checks audit events. | Empty result shows zero totals with clear filter state. |
