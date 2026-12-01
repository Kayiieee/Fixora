# System architecture

Use a modular Django application. Django templates and Bootstrap serve the administrative website. DRF serves JSON and authorized media to one Flutter app with two role-specific journeys. PostgreSQL is the shared source of record. Django sessions protect web requests and a DRF-compatible token scheme authenticates mobile requests. Recommend short-lived access tokens with rotating refresh tokens and explicit revocation semantics, subject to compatibility verification in Phase 2.

```mermaid
flowchart LR
    W[Admin browser] -->|HTTPS and session| D[Django templates and views]
    F[Flutter on Android] -->|HTTPS and token| A[DRF API]
    D --> S[Shared permission, workflow and query logic]
    A --> S
    S --> P[(PostgreSQL)]
    S --> M[(Private media)]
```

| Module | Ownership |
| --- | --- |
| accounts | Custom user, authentication, role and profile policies |
| facilities | Buildings, rooms, categories and active reference lookup |
| maintenance | Requests, assignments, notes, evidence, workflow and audit |
| notifications | Recipient inbox and read state |
| Administrative views | Dashboard, records, workflow forms and report presentation |
| Reporting queries | Reusable database queries consumed by web and API |

DRF serializers validate input and Django forms validate web submissions. Both call shared workflow logic so a rule such as who can close a request is defined in one place. Scope querysets before search and pagination. Treat attachments as private by default and authorize each object against its parent. Restrict Django's built-in admin to system operators and constrain operational workflow fields. Use HTTPS, CSRF tokens for session-based form writes, secret configuration via environment, limited production DB privileges, and synthetic fixtures.

Proposed repository layout, subject to Phase 2 workspace approval.

```text
Fixora/
  backend/
    config/
    accounts/
    facilities/
    maintenance/
    notifications/
    templates/
    static/
    docs/
    manage.py
    requirements.txt
  mobile/
    lib/
      core/
      features/auth/
      features/requester/
      features/technician/
    test/
    android/
```

The Flutter app keeps API clients and secure credential storage in core and separates each feature's widgets, state and data access. Django contains the business rules and persists data. Verify the parent repository boundary before creating the proposed sibling mobile directory.
