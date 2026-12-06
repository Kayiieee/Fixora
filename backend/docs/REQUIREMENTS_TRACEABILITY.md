# Requirements traceability

Sources abbreviate the [capstone brief](Proposed%20Project.md) and supplied Master Instructions. Acceptance IDs refer to the [testing plan](TESTING_PLAN.md). A16 passed setup and migration checks. A01 passed for Phase 4 authentication and profile routes and record-scoping queries. Request and evidence HTTP authorization checks belong to their owning phases. See [project progress](PROJECT_PROGRESS.md).

| Requirement | Source | Phase | Acceptance |
| --- | --- | --- | --- |
| F01 Roles, profiles, sessions, account management and access | Brief C, common; master 3–5 and 10 | 3, 4, 5, 8, 10 | A01, A07, A09 |
| F02 Facility and category management and technician directory | Brief C, F; master phase 5 | 5, 8 | A02 passed in Phase 5. A07 web checks are scheduled for Phase 8. |
| F03 Request submit, classification, edit, photo and tracking | Brief C–F; master phase 6 and 11 | 6, 11 | A03 passed for the live physical Android transaction, PostgreSQL persistence, private photo and Django admin visibility. A10 requester workflow completion remains scheduled for Phase 11. |
| F04 Admin review, assignment, priority and workload | Brief C; master phases 7–8 | 7, 8, 13 | A04, A07, A12 |
| F05 Assigned work, notes, photos, history and progress | Brief C–D; master phases 7, 12 | 7, 12 | A05, A11 |
| F06 Linear state flow, history and acknowledgment | Brief C–D; master phases 7 and 11 | 6, 7, 11 | A03, A04, A06, A10, A13 |
| F07 In-app notifications and read states | Brief C; master phase 13 | 7, 11–13 | A10, A11, A12 |
| F08 Reporting, audit trail and dashboard | Brief C; master phases 8 and 13 | 7, 8, 13 | A07, A12 |
| F09 Dedicated web, Flutter role screens and live records | Brief minimum and common; master phases 8, 10–12 | 6, 8, 10–12 | A03, A07, A09–A11 |
| N01 Mandatory stack, modularity, setup and PostgreSQL integrity | Brief minimum and common; master 2, 5 and 8 | 2, 3, 14 | A13, A16 |
| N02 Credential, input, media and request security | Brief common; master 10 | 4, 6, 7, 9, 10, 14, 15 | A01, A03, A05, A06, A08, A09, A14 |
| N03 API implementation and documentation | Brief E and common; master phase 9 | 4–7, 9, 13 | A08, A13 |
| N04 UI quality, error states and accessibility | Brief common; master 9 | 8, 10–12, 14 | A07, A09–A11, A13 |
| N05 Testing and truthful evidence | Brief common, rubric; master phase 14 | 3–14 | A01–A13, A16 |
| N06 Deployment, private storage and Android release | Brief submission and common; master phase 15 | 15 | A14 |
| N07 Source, GitHub, reports, guides, manuscript and live demo | Brief E, rubric and submission; master 6–7, 11–13 and phase 16 | 0–16 | P00, P01, A13–A15 |
| P00 Discovery and Git baseline | Master Phase 0 | 0 | P00 |
| P01 Planning, designs, traceability and approval | Brief common; master Phase 1 | 1 | P01 |

Rubric evidence follows F01–F09 and A13 for functional completeness (25%), N01–N03 for backend/API (20%), A09–A11 for Flutter (20%), A16 and A06 for integrity (10%), A01–A13 for quality (10%), A15 and planning artifacts for documentation (10%), and A13–A14 for deployment/demonstration (5%).
