# Business rules

All workflow and permission decisions apply to the web and API. Values and policies designated proposed are in [DECISION_LOG.md](DECISION_LOG.md).

| Transition or action | Actor and guard | Side effects |
| --- | --- | --- |
| Create → Submitted | Requester with valid active category and location, description, valid submission evidence | Generate unique reference and history entry. |
| Edit Submitted | Owner while still Submitted, proposed | Update allowlisted fields and record an audit event. |
| Submitted → Under Review | Admin | Record actor and time. |
| Set priority | Admin before closure, proposed. Levels Low, Normal, High, Urgent | Audit old/new value. |
| Under Review → Assigned | Admin selects active technician | Create active assignment, record history and notify technician. |
| Assigned → In Progress | Assigned technician | Record start transition. |
| Record progress | Assigned technician while In Progress | Save work note and permitted evidence. |
| In Progress → Completed | Assigned technician with work summary and approved evidence | Save completion time and status, notify requester. |
| Acknowledge | Owner while Completed | Store one timestamped confirmation. |
| Completed → Closed | Admin after acknowledgment, proposed | Write closure time, history and requester notification. |

Notify the requester of status changes after submission. A submission image may serve as before evidence under the proposed policy. References are deactivated when in use. Preserve assignment and history records. Explicit actions and server-derived actor, ownership, role and status prevent direct writes via generic edits. Serialize competing changes with row locks, validate current state in the same database transaction, and commit history and notification rows together. Stage photos and clean up failed uploads since a database rollback cannot roll back file storage.

```mermaid
flowchart TD
    A[Requester submits photo and concern] --> B{Validation passes}
    B -->|No| A
    B -->|Yes| C[Submitted]
    C --> D[Admin reviews: Under Review]
    D --> E[Admin assigns: Assigned]
    E --> F[Technician starts: In Progress]
    F --> G{Notes and evidence ready}
    G -->|No| F
    G -->|Yes| H[Technician completes: Completed]
    H --> I[Requester acknowledges]
    I --> J[Admin closes: Closed]
```

Report filters include both selected dates in the campus timezone configured by `REPORT_TIME_ZONE`. Queries use the start of the first date and stop before the start of the day after the last date. Pending covers Submitted through In Progress at query time and uses submission date. Workload counts current assignments for active technicians on Assigned or In Progress requests and uses submission date. Completed work covers Completed and Closed requests and uses completion date. Turnaround is the elapsed time from submission to completion, averaged over requests completed in the selected period. Audit uses the event date. An empty period shows zero records and an unavailable average.
