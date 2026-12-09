# Fixora project remediation plan

This plan addresses the remaining gaps identified against the capstone brief. Deployment and signed-release work begin only after the functional and evidence requirements pass on the current revision.

## Part 1 Image evidence and attachment viewing

### Goal

Make requester and technician photos visible through authorized web and mobile interfaces.

### Work

- Add attachment metadata and protected content loading to the Flutter API client.
- Display submission, before, progress, and completion images in requester request details.
- Display the original request image and completion evidence in technician task details.
- Display all authorized attachments in the administrator request-detail page.
- Show loading, empty, unavailable-file, and permission-error states.
- Keep private media authorization enforced by the request owner, assigned technician, or administrator role.

### Acceptance

- A requester can view evidence for their own request.
- An assigned technician can view evidence for the assigned request.
- An unrelated requester or technician receives no evidence.
- An administrator can view evidence from the request-detail page.
- A05 and the image portions of A10, A11, and A13 pass.

## Part 2 Requester mobile completion

### Goal

Complete the requester journey required by the brief.

### Work

- Add a full request-detail screen with location, category, priority, status, timeline, notes, and attachments.
- Add editing for requests that remain Submitted.
- Add protected evidence viewing and image preview.
- Add profile display and allowed profile editing.
- Add request and notification pagination.
- Handle expired access tokens by refreshing once, then showing a clear sign-in state if refresh fails.

### Acceptance

- A requester can submit, edit, list, inspect, and acknowledge a request.
- A requester can see status changes, notes, timeline entries, notifications, and evidence.
- Submitted requests become read-only after review.
- A10 passes on the physical Android device.

## Part 3 Technician mobile completion

### Goal

Complete the technician journey required by the brief.

### Work

- Add a task-detail screen with location, category, priority, requester description, and evidence.
- Add status filtering for assigned and completed work.
- Add progress-photo upload where the workflow permits it.
- Display progress notes and completion history.
- Add technician notifications with navigation to the related task.
- Add technician profile display and logout.
- Confirm assignment-scoped access for every task, note, and attachment.

### Acceptance

- A technician sees only assigned records.
- A technician can start work, add notes and evidence, and complete work.
- A technician can inspect the original request photo and completion evidence.
- A11 passes on the physical Android device.

## Part 4 Administrator operations completion

### Goal

Complete the web administration surface described in the brief and UI plan.

### Work

- Add attachment previews and download actions to request detail.
- Display work notes, assignment history, and complete status history.
- Add administrator screens for technician accounts, buildings, rooms, and categories.
- Add workload and maintenance-history screens.
- Add report filters for date range and relevant dimensions.
- Add paginated audit browsing.
- Convert workflow conflicts into clear page messages and preserve the current form state where possible.

### Acceptance

- An administrator can manage every required directory and workflow action.
- Dashboard, queue, detail, workload, history, reports, and audit pages use live PostgreSQL records.
- Keyboard navigation and narrow layouts remain usable.
- A07 passes.

## Part 5 API, OpenAPI, and collection alignment

### Goal

Make the implementation, documentation, schema, and Postman collection describe the same contract.

### Work

- Compare every route in `API_SPECIFICATION.md` with `config/urls.py` and the viewsets.
- Implement missing read routes for assignments and work updates where required by the UI.
- Add report date and dimension filters or record an approved scope reduction.
- Add audit pagination.
- Add serializer declarations and custom authentication schema support for drf-spectacular.
- Expand the Postman collection with authentication, invalid input, forbidden access, conflicts, attachments, workflow actions, and reports.
- Add contract tests for protected attachment responses and error formats.

### Acceptance

- Swagger describes the actual request and response shapes.
- Postman covers the required success and failure paths.
- A08 passes without undocumented functional routes.

## Part 6 Integration and physical-device verification

### Goal

Prove the complete capstone transaction with evidence.

### Work

- Run Django checks, migration drift checks, and the full backend suite.
- Run Flutter analysis, widget tests, and the Android debug build.
- Test with two requesters, two technicians, and one administrator.
- Verify cross-user record, note, notification, and attachment isolation.
- Run the complete physical workflow.

### Required demonstration

1. Requester submits a request with a photo.
2. Administrator reviews it, sets priority, and assigns a technician.
3. Technician views the original photo, starts work, adds a note, and uploads completion evidence.
4. Requester views the updated status, timeline, notes, and evidence, then acknowledges the repair.
5. Administrator closes the request and verifies history, audit, notifications, and reports.

### Acceptance

- A05, A07, A08, A09, A10, A11, A12, and A13 have recorded pass results.
- Save the request reference, revision, device, steps, expected result, observed result, and screenshots or logs.

## Part 7 Deployment and signed release

### Goal

Deliver the production backend and signed Android APK only after Part 6 passes.

### Work

- Choose the host, domain, budget, private media storage, backup method, and APK distribution method.
- Configure production environment variables with `DEBUG=False`, allowed hosts, HTTPS redirect, HSTS, trusted origins, SMTP, PostgreSQL, static files, and private media.
- Run `check --deploy`, migrate, collect static files, and verify private media authorization.
- Configure a private Android release keystore and document recovery ownership.
- Build the signed APK using the production HTTPS API URL.
- Install the release APK and repeat the smoke workflow.
- Rehearse database and media restore.

### Acceptance

- A14 passes against the deployed HTTPS backend.
- The signed APK reaches the API and retrieves authorized evidence.
- Records and media remain available after a service restart and restore rehearsal.
- Save deployment URL, APK version, Git revision, checksum, and restore result.

## Part 8 Final submission

### Goal

Prepare the complete capstone package.

### Work

- Update progress, changelog, decision log, and requirements traceability.
- Finish the manuscript, architecture and database diagrams, API documentation, installation guide, deployment guide, and role-based user guide.
- Replace the starter mobile README with Fixora setup and build instructions.
- Prepare the demonstration script and representative synthetic data.
- Review repository history, remove accidental secrets and generated files, and create the release tag.

### Acceptance

- A15 passes.
- The source, signed APK, documentation, test evidence, deployment details, and demonstration script are complete and reproducible.

## Execution order

Complete Parts 1–3 first because they unblock the required requester and technician journeys. Complete Part 4 in parallel after the attachment model is verified. Complete Part 5 before recording final API evidence. Parts 6–8 are sequential release gates.
