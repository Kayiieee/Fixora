# PostgreSQL database design

```mermaid
erDiagram
    USER ||--o{ SERVICE_REQUEST : submits
    BUILDING ||--o{ ROOM : contains
    ROOM ||--o{ SERVICE_REQUEST : locates
    CATEGORY ||--o{ SERVICE_REQUEST : classifies
    SERVICE_REQUEST ||--o{ ASSIGNMENT : has
    USER ||--o{ ASSIGNMENT : works
    ASSIGNMENT ||--o{ MAINTENANCE_UPDATE : records
    SERVICE_REQUEST ||--o{ ATTACHMENT : owns
    MAINTENANCE_UPDATE o|--o{ ATTACHMENT : documents
    SERVICE_REQUEST ||--o{ STATUS_HISTORY : tracks
    SERVICE_REQUEST ||--o{ AUDIT_EVENT : audits
    USER ||--o{ NOTIFICATION : receives
    SERVICE_REQUEST ||--o{ NOTIFICATION : concerns
```

## Data dictionary

Each table has a surrogate primary key. FK denotes foreign key. Times are timezone-aware and stored consistently. `?` denotes nullable.

| Entity | Fields beyond primary key | Rules |
| --- | --- | --- |
| User | login identifier, password hash, display name, role, active, joined_at | Unique login, supported role choices. Inherit Django's password handling. |
| Building | code, name, active | Unique code. Deactivate referenced records. |
| Room | building FK, code, name, active | Unique building/code pair. |
| Category | code, name, active | Unique code. |
| ServiceRequest | reference, requester FK, room FK, category FK, description, status, priority, submitted_at, updated_at, completed_at?, acknowledged_at?, acknowledged_by FK?, closed_at? | Unique immutable reference. Derive building from room. Status/priority choices and timestamp order enforced as applicable. |
| Assignment | request FK, technician FK, assigned_by FK, assigned_at, ended_at? | Unique active assignment per request. Lock parent before updating. Retain history. |
| MaintenanceUpdate | assignment FK, author FK, note, kind, created_at | Kind progress or completion. Actor must match assignee when written. |
| Attachment | request FK, update FK?, uploader FK, storage key, purpose, media_type, byte_size, created_at | Unique private key, positive size, purpose submission/before/after. If update is set, verify its request matches. |
| StatusHistory | request FK, actor FK, from_status?, to_status, created_at | Append-only in application. Null prior status for initial event. |
| AuditEvent | request FK?, actor FK, action, target type and ID, safe metadata, created_at | Append-only for admin and workflow events. Metadata excludes tokens and private file locations. |
| Notification | recipient FK, request FK, kind, event key, created_at, read_at? | Unique recipient/event key prevents duplicate alerts. |

Phase 3 implemented these tables in four initial migrations. The custom user extends Django's `AbstractUser` with `display_name` and a constrained role. Django's username is the initial login identifier, and its password and staff permissions remain separate from the Fixora role. Requests use a generated UUID as their public reference and retain the numeric primary key for joins. The room links to its building.

Foreign-key protection preserves historical records. Administrators can deactivate accounts and reference rows. PostgreSQL enforces unique room codes per building, one open assignment per request, valid choices and timestamp order, notification deduplication, and positive attachment sizes. Request owner/status and submission time, completion time, active technician assignments, and recipient/read time have indexes. Model validation checks the technician on work updates and the parent request on linked evidence. Future workflow services must invoke validation and enforce actor roles and lifecycle transitions inside the transaction. The PostgreSQL setup uses a fresh dedicated database, and the old SQLite data remains separate.
