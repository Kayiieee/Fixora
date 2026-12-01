# Web and mobile screen specifications

## Shared design

Use a light neutral background, dark text, teal primary actions and labeled status badges. Use Bootstrap components on the web and Flutter Material components on Android. Use system sans-serif typography, clear headings and field labels, visible keyboard focus, a consistent spacing scale and contrast verification. Show errors beside fields and a summary on failed submission. Preserve the form state on recoverable errors and expose retry for network failures. Disable repeat submission while a request is in flight.

| Web screen | Layout and primary actions |
| --- | --- |
| Login and profile | Focused sign-in form. Profile displays account attributes and logout. |
| Dashboard | Sidebar or compact drawer, database-backed status cards, actionable queues and recent activity. |
| Service request list | Search, filters, paginated table with reference, priority, status, location and assignee. |
| Request detail / dispatch | Summary, evidence, timeline and work notes. Review, priority, assign and close actions appear when eligible. |
| Workload | Technician table with active count and filtered task drill-down. |
| Users / technicians | Searchable directory, account form and activation control. |
| Buildings / rooms / categories | Indexed tables and reusable create/edit forms, with room list scoped to a building. |
| Maintenance history | Filterable completed and closed request history with detail links. |
| Reports | Date and dimension selectors, totals and row drill-down. |
| Audit | Paginated event stream with actor, action, target and time. |

| Android screen | Layout and primary actions |
| --- | --- |
| Sign-in | Credentials form, clear validation, session-expiration prompt and role routing. |
| Requester dashboard | New request action, active requests and unread notifications. |
| Create/edit request | Building then room, category, description, photo picker and preview, submit/save. |
| Requester history and detail | Filtered cards, details, protected evidence, status timeline, eligible edit and acknowledge action. |
| Technician dashboard / task list | Assigned work by priority, status filters and completed history. |
| Technician task detail | Location, priority, evidence and notes. Start, record progress, add photos and complete. |
| Notifications | Read/unread list, mark read and navigate to authorized record. |
| Profile | Account information and logout under both roles. |

Each data page defines loading, empty, error and offline states. Offline messages explain that submission needs a connection; retry reconnects with the API. Use readable touch targets and status labels independent of color. Validate using narrow and common Android screens and a keyboard-operated desktop browser.
