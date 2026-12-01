# Fixora project analysis

Fixora centralizes campus maintenance reporting, dispatch, and resolution. Students, faculty, and staff report issues from Android. Maintenance administrators triage and assign work on the web. Technicians document repairs from Android. The system gives campus personnel one place to see ownership, progress, evidence, and elapsed time.

## Sources and current state

- [Capstone brief](Proposed%20Project.md) establishes minimum scope, deliverables, and grading. Master Project Development Instructions supplied with the request add phase gates and development requirements.
- Repository root is the parent of this backend directory. Git reports an unborn `master`, no commits, no remote, and an untracked backend.
- The backend has a Django scaffold with accounts, facilities, maintenance, and notifications app directories, a dependency file, local SQLite database, virtual environment, and generated caches. Models, tests, and views are starter stubs. No Flutter app was found at the repository root. Local artifacts are excluded from the documentation change.
- PostgreSQL is the required application database. The existing SQLite file has unknown provenance and must be preserved until its disposition is approved if needed.

## Problem and measurable objectives

An issue can pass between reporting, dispatch, and repair teams without a shared record of current status, owner, or completed work. Verify these outcomes using the acceptance tests in [TESTING_PLAN.md](TESTING_PLAN.md).

1. A requester can submit a categorized concern with a photo and retrieve the same persisted reference and status.
2. An administrator can review and assign the concern and see actual workload and report totals.
3. An assigned technician can start and complete work with timestamped notes and evidence.
4. The requester can see updates and acknowledge the resolution before the concern is closed under the approved policy.
5. Tests demonstrate that unrelated requesters and technicians cannot access private records or evidence.

## Scope

Campus buildings, classrooms, furniture, electrical and plumbing systems, and IT equipment. The required surfaces are one Flutter Android app with requester and technician journeys, a dedicated Django administrator website, authenticated DRF endpoints, and PostgreSQL. In-app notifications, audit records, and reporting are included. Push/email alerts, offline submission, SSO, preventive maintenance, maps, inventory, and service-level automation are optional enhancements outside this baseline.

## Approval questions

| Decision | Proposed baseline |
| --- | --- |
| Account provisioning and recovery | Administrator provisions accounts. Confirm campus identifier, self-registration expectations, and reset process. |
| Editing and closure | Requesters edit only Submitted requests. Acknowledgment records who confirmed resolution. An administrator then closes the case. Confirm closure actor and handling of no response. |
| Exceptions and workload | Linear workflow with a first assignment only for the baseline. Confirm whether reassignment, cancellation, reopening, or rejected work is required. |
| Location and evidence | Require a room and a submission photo. Confirm use of designated common-area rooms, required completion evidence, upload limits, and campus retention rules. |
| Metrics and delivery | Confirm reporting period rules, campus timezone, hosting constraints, demonstration device, deadline, and manuscript template. |
| Git | Confirm develop for integration and main for stable releases. Supply the GitHub repository URL. |

## Risks

| Risk | Mitigation |
| --- | --- |
| First migration locks in the wrong user model | Define the custom user before fresh PostgreSQL migrations and inspect existing local data needs. |
| Android connection or signing fails late | Prove phone connectivity in Phase 6 and rehearse the signed release before final submission. |
| Two admins or a retry race to change a request | Lock the request in the transaction, validate current state, and make duplicate attempts harmless. |
| Private incident photos leak | Validate and store photos privately, apply record authorization on retrieval, and use synthetic demo evidence. |
| Reports disagree across screens | Use shared query definitions and verify exact counts against fixtures. |
| Scope expands beyond the rubric | Record proposed changes, cost and acceptance impact before approval. |
