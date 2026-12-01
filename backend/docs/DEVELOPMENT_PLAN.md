# Development roadmap

Work one phase at a time. Start by reading the capstone brief, this roadmap, progress and decisions, then inspect Git and verify prerequisites. Identify files and acceptance checks before editing. Build a small vertical slice, validate it, review diffs and secrets, record evidence and update progress, traceability, decisions and changelog. Commit only phase work, push to the agreed branch, verify delivery and report results. Await the student's direction at each phase boundary.

| Phase | Depends on | Work and measurable exit gate |
| --- | --- | --- |
| 0 Discovery | Brief and repository | Review source requirements and scaffold, identify scope, roles, gaps and rubric. Accept when analysis and traceability cover the supplied brief and questions are logged. |
| 1 Design | 0 | Draft requirements, workflows, permissions, architecture, ERD, dictionary, API, screens and verification plan. Accept when document coverage passes review and the student approves the blueprint. |
| 2 Environment | 1 approved | Verify Python, Git, PostgreSQL, Flutter and Android SDK, resolve compatible pins, reuse Django scaffold, initialize Flutter, configure venv, ignores, env example and setup README. Accept when the setup portion of A16, Django checks, Flutter toolchain and Git remote are verified. |
| 3 Backend foundation | 2 | Configure PostgreSQL, custom user before first PostgreSQL migration, roles, constraints, admin and synthetic fixtures. Accept when the migration and integrity portion of A16 passes. |
| 4 Auth | 3 | Session and mobile token flows, profiles, role and object visibility. Accept when A01 passes at the available entry points. |
| 5 Facilities | 4 | Build facility/category and technician management with scoped lookup, CRUD and APIs. Accept when A02 passes. |
| 6 Requests | 5 | Submit, edit, list, detail, reference, photos, initial history and minimal Flutter form. Accept when A03 proves the first live transaction from Android to Django web. |
| 7 Workflow | 6 | Review, priority, assign, notes, photo evidence, completion, acknowledgment and closure via shared services. Accept when A04–A06 pass, including competing actions. |
| 8 Admin web | 7 | Responsive operations screens, queries, dashboard, maintenance history, audit and reports. Accept when A07 passes on real records, with reporting cross-check in 13. |
| 9 REST API | 7, 8 | Complete scope, serializers, filters, schemas, examples and collection. Endpoints begin in the owning phases. Accept when A08 passes for the published contract. |
| 10 Flutter foundation | 9 and Phase 6 slice | Consolidate architecture, API client, state, secure storage, theme, role routing and robust states. Accept when A09 passes for shared flows. |
| 11 Requester mobile | 10 | Complete create/edit, timeline, history, acknowledgment, notifications and profile. Accept when A10 passes on Android. |
| 12 Technician mobile | 10 | Complete task list, priority, notes, updates, evidence, work history and profile. Accept when A11 passes on Android. |
| 13 Monitoring | 8, 9, 11, 12 | Finish inbox, audit and report coverage started during workflow development. Accept when A12 matches expected results against fixtures. |
| 14 Integration and QA | 13 | Run full test plan and device workflow, resolve critical bugs, record real evidence. Accept when A13 passes with no unresolved critical issues. |
| 15 Deployment and release | 14 | Deploy HTTPS backend with PostgreSQL and protected media, sign and verify Android release. Accept when A14 passes. |
| 16 Submission | 15 | Review code, finalize evidence, manuscript, manuals, demo and release tag. Accept when A15 and the final checklist pass. |

## Git approach

Propose develop for integration and main for stable releases, with optional feature/phase and fix branches. Agree on branch and remote before publishing. Use conventional commits, stage narrowly, and keep environment files, local DB, caches, build assets, private records and signing credentials out of source control. Preserve history and user work. Main merges, paid resources and destructive changes require approval. The parent Git metadata is outside the writable backend root.

## Definition of done

Every phase has checked exit criteria, reviewed phase diffs, recorded passing applicable tests or explicitly documented gaps, updated planning records, and no unresolved critical regression. Record verified commit and push status. Final release also requires the complete audited transaction and device-tested APK.

## Final submission checklist

- [ ] Manuscript with problem, scope, objectives, design, implementation, testing and conclusions.
- [ ] Approved SRS, use cases and activity diagrams, architecture, ERD, dictionary and screen designs.
- [ ] Django/web and Flutter source, dependency definitions, README, safe configuration example, migrations and synthetic sample data.
- [ ] Versioned working API, Swagger, examples and API test collection.
- [ ] Actual functional, integration and authorization results with defect dispositions.
- [ ] Deployment, Android installation and user guides.
- [ ] HTTPS deployed backend, persistent database and protected media, signed installable release APK tested on Android.
- [ ] Complete GitHub history and release tag.
- [ ] Live demonstration script and representative data covering A13.
