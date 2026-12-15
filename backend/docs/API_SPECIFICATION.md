# API contract

The runnable OpenAPI document is available at `/api/v1/schema/?format=json` and the interactive Swagger UI at `/api/v1/docs/`. The importable Postman collection is `docs/fixora-api.postman_collection.json`.

Base path is `/api/v1/`. Endpoints use DRF. Roles are R requester, A maintenance administrator, T assigned technician. Record scope in [SOFTWARE_REQUIREMENTS.md](SOFTWARE_REQUIREMENTS.md) applies before pagination and to nested objects.

| Method and path relative to base | Role | Inputs or result |
| --- | --- | --- |
| POST auth/login/ | Public | Credentials → access and refresh credentials, role/profile |
| POST auth/register/ | Public | Username, display name, and password → requester profile (201). Sign in separately. |
| POST auth/refresh/, auth/logout/ | Credential holder | Refresh token → rotated credentials or 204 on logout |
| GET, PATCH me/ | R/A/T | Own profile and allowlisted profile fields |
| GET, POST buildings/, categories/, buildings/{id}/rooms/ | GET R/A/T, POST A | Browse scoped reference data or create |
| GET, PATCH, DELETE buildings/{id}/, rooms/{id}/, categories/{id}/ | GET R/A/T, writes A | Reference detail, edit or deactivate |
| GET, POST users/ | A | List or provision technician accounts |
| GET, PATCH, DELETE users/{id}/ | A | Inspect, update or deactivate a technician |
| GET, POST requests/ | GET R/A/T, POST R | Scoped list or multipart create with room, category, description, photo |
| GET, PATCH requests/{id}/ | GET R/A/T, PATCH R | Scoped detail or eligible edits of description, location and category |
| POST requests/{id}/review/, close/ | A | Explicit state change |
| PATCH requests/{id}/priority/ | A | Valid priority |
| GET, POST requests/{id}/assignments/ | GET A/T in scope, POST A | Assignment history in scope, or technician ID to assign |
| POST requests/{id}/start/ | T | Start assigned work |
| GET, POST requests/{id}/updates/ | GET R/A/T in scope, POST T | Visible work updates, or create work note |
| POST requests/{id}/complete/ | T | Completion note and approved evidence IDs |
| POST requests/{id}/acknowledge/ | R | Acknowledge owned Completed record |
| GET requests/{id}/history/ | R/A/T | Scoped timestamped timeline |
| GET, POST requests/{id}/attachments/ | GET R/A/T, POST T within approved stage | Metadata listing or multipart work evidence |
| GET requests/{id}/attachments/{file_id}/content/ | R/A/T | Protected binary response |
| GET requests/{id}/attachments/{file_id}/preview/ | R/A/T | Protected JPEG preview up to 480 × 360 |
| GET notifications/ | R/A/T | Own inbox with optional read-state filter |
| POST notifications/{id}/read/ | R/A/T | Mark own item read idempotently |
| GET reports/pending/, completed/, workload/, turnaround/ | A | Actual records and aggregates, date and relevant dimensions |
| GET audit/ | A | Paginated administrative audit trail |
| GET schema/, docs/ | Approved access | OpenAPI document and Swagger UI |

## Monitoring filters

- Reports and audit accept optional `date_from` and `date_to` calendar dates in `YYYY-MM-DD` format, and optional `building` and `category` codes. Both dates are inclusive in `REPORT_TIME_ZONE`, which defaults to Asia/Manila. An omitted date leaves that end of the period open. Invalid filters return HTTP 400.
- Pending reports count requests currently Submitted, Under Review, Assigned, or In Progress and filter by submission date. Workload also filters by submission date and counts current assignments for active technicians on Assigned or In Progress requests. Pass an optional `technician` ID to limit the workload response to that technician.
- Completed and turnaround reports filter by completion date and include Completed and Closed requests with a completion timestamp. Turnaround measures elapsed time from submission to completion. The API returns `null` for an empty average and `0.0` for a zero-duration average.
- Audit filters by event date. Building or category filters include only events linked to matching requests. Audit returns the total count, next and previous page links, and results ordered by event time and ID, newest first. It accepts `page` and `page_size`, with a default and maximum page size of 100. Individual audit entries keep the same fields.

## Phase 4 authentication contract

- Login accepts JSON `{"username":"your-username","password":"your-password"}`. Success returns `access`, `refresh`, `access_expires_at`, `refresh_expires_at` and `profile`. Profile contains `id`, `username`, `display_name` and `role`. Invalid credentials return HTTP 401.
- Send `Authorization: Bearer <access>` for protected routes. Access lasts up to 15 minutes. Both token values are opaque. Use the returned expiry timestamps to manage the session.
- Refresh accepts JSON `{"refresh":"<refresh>"}` and returns both replacement tokens and their expiry timestamps. Store the pair together and serialize refresh calls. Both previous tokens stop working after rotation. The absolute session lifetime is seven days from login.
- Logout accepts the same JSON payload and returns HTTP 204. It revokes the matching session. Repeating logout with the same well-formed token still returns HTTP 204. Sign-ins on other devices have separate sessions.
- GET `me/` returns the signed-in profile. PATCH accepts `display_name` as the only writable field. Mobile API tokens belong in Android secure storage once the Flutter authentication client is implemented.

## Phase 5 directory contract

- Lists accept `search`, `active=true|false`, `page`, and `page_size`. Page size defaults to 20 and is capped at 100.
- Requesters see active buildings, rooms and categories. Technicians see active references for their current assignments. Rooms under an inactive building are hidden from both roles. Administrators can see inactive records and make changes.
- Create a room under `buildings/{id}/rooms/`. The URL determines the building. Room codes must be unique within that building, and the building stays fixed after creation.
- A successful DELETE returns 204 and deactivates the record. PATCH `active=true` to reactivate reference records. Existing requests retain their links.
- The administrator-only `users/` directory manages technician accounts. POST requires a username and initial password. PATCH supports display name, email, password and `is_active`. Technician role and platform privileges are server-controlled. Deactivation revokes the technician's mobile sessions and preserves assignments.

## Phase 6 request submission

- Requesters submit multipart fields such as `room=12`, `category=3`, `description=Ceiling light flickers` and `photo=<file>`. The server derives the building from the room and returns HTTP 201 with a generated UUID reference and status `submitted`.
- A client can send an optional UUID in the `Idempotency-Key` header when submitting a request. Reusing that key for the same requester returns the original request. The authenticated requester can check `GET requests/submission/?key=<uuid>` after an interrupted upload. The response contains `reference` with the committed request reference or `null` when the request has yet to appear.
- Technician progress updates accept an optional UUID `operation_key` in the request body. A retry with the same key and note on that assignment returns the original work note. A changed note with the same key returns HTTP 409.
- Evidence must be a single JPEG or PNG up to 5 MB and 16 megapixels. The server normalizes accepted files to JPEG and strips uploaded metadata.
- PATCH accepts `room`, `category` and `description` for the owner while the request is Submitted. Server-managed fields are read-only. HTTP 409 indicates the request is past the editable stage.
- GET `history/` returns the status timeline, and GET `attachments/` returns scoped evidence metadata. Evidence content is served through an authorized private route.

List responses contain `count`, `next`, `previous` and `results`. Requests support authorized status/category/location/date filters and reference/description search where useful. Use 200 for read/update, 201 for create, 204 for successful no-content actions, 400 for validation, 401 for missing/invalid mobile credentials, 403 for known disallowed roles, 404 for inaccessible objects, 409 for incompatible workflow state, and 429 for throttling. Example 400 response is `{"code":"validation_error","message":"Check the submitted fields.","fields":{"photo":["Select an image."]}}`. Document malformed uploads, token errors, and permission behavior in OpenAPI. Phase 9 ships runnable API collection using environment variables for base URL and demo credentials, with representative valid and invalid outcomes.
