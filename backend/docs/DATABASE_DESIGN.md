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

Use foreign-key protection to preserve historical records and deactivate referenced accounts and reference rows. Index request owner and submission time, status and submission time, completion time, technician and active assignment, and recipient and read time according to measured query needs. Keep role, assignment, lifecycle and timestamp guards in the shared transaction where they span tables. Validate with a fresh PostgreSQL migration and fixture set. Confirm handling of existing SQLite data before any migration or cleanup.
