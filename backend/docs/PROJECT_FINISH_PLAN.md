# Fixora project finish plan

**Target window · 7–10 working days from kickoff**

Aim for a complete physical Android and web demonstration by the end of Day 6, then use the remaining days for deployment, signing, and submission. This is a planning estimate based on reusing the existing Django workflow and Flutter API client. It assumes access to an Android device and a hosting decision by Day 2. The plan starts from the [project status report](PROJECT_STATUS_REPORT.md).

## Schedule and completion checks

| When | Work | Completion check |
| --- | --- | --- |
| **Days 1–2** | Restore technician task selection, Start Work, progress notes, and completion with a photo. Connect the requester timeline and acknowledgment to the existing API. Confirm the dashboard as the intended administrator landing page and align the failing login test with that decision. Clear the five Flutter analyzer lints. | With synthetic accounts, an assigned technician completes a task in Flutter. The requester sees the updated status and acknowledges it in Flutter. The administrator can close it on the web. Django checks, migration drift, the backend test suite, Flutter analysis, and widget tests pass. |
| **Days 3–4** | Finish requester editing while Submitted, protected evidence viewing, profiles, technician priority and work history, technician notifications, list pagination, and expired-session handling. Cover the restored phone actions with widget or integration tests. Verify access to administrator directories and evidence, and check narrow layouts and keyboard navigation. | A07 and A09–A11 have recorded results on the current revision. Test with a second requester and technician to verify that unrelated records and evidence stay inaccessible. |
| **Days 5–6** | Align Swagger, the written API contract, and Postman with the implemented routes and payloads. Resolve promised filters and audit pagination or record an approved scope change. Verify monitoring with synthetic records that have known status counts, workload, and turnaround. Build a fresh APK and run the complete capstone demo on a physical Android device. | A08, A12, and A13 pass. Save one request reference that connects submission, web dispatch, technician completion, requester acknowledgment, administrator closure, and the matching history, notifications, audit, and reports. |
| **Days 7–8** | Deploy the verified revision to the approved host. Configure HTTPS, production PostgreSQL, static files, and persistent private media. Set up and rehearse database and media restore. Build a properly signed release APK pointing at the production HTTPS URL and install it on the physical device. | A14 passes. The signed APK reaches the deployed backend, a sample workflow completes, and records and authorized evidence survive a restart. Save the release version, Git revision, APK checksum, and backup restore result. |
| **Days 9–10** | Use this time for deployment fixes, a final demo rehearsal, and submission review. Finish the manuscript, role-based manual, installation guide, deployment guide, and updated README and traceability. Verify the repository and tag the tested revision. | A15 passes. The submission includes linked source and release tag, the signed APK and checksum, deployment URL, guides, diagrams, test results, and a repeatable demo script. |

Acceptance IDs refer to the [testing plan](TESTING_PLAN.md). If one day’s check slips, start independent work from the next row and keep the dependent release check open.

## Decisions and parallel work

- **At kickoff**, confirm the demo device, access to synthetic requester, technician, and administrator accounts, and the submission deadline and manuscript format. Assign an owner for each deliverable and its verification.
- **By Day 2**, confirm the host, spending limit, production URL, private media and backup setup, signing-key custodian, and APK distribution channel. While implementation is underway, prepare the hosting configuration and synthetic demo scenario. Deploy the verified revision after A13 passes. [Deployment plan](DEPLOYMENT_PLAN.md)
- **From Day 1**, draft the manuscript, installation guide, and demo script. Record evidence as each check passes. Capture the Git revision or APK version, request reference if applicable, expected and observed result, and any open defect. Finish the release screenshots and final results after running the signed APK. [Submission checklist](DEVELOPMENT_PLAN.md#final-submission-checklist)
- **If time tightens**, defer visual polish and optional features such as push notifications or offline submission. If hosting approval slips, keep testing with the local backend and finish the submission drafts. The signed APK and deployed demonstration stay open until A14 passes.

## Physical-device rehearsal

1. A requester signs in, submits a concern with a photo, and saves the request reference.
2. An administrator opens the same reference on the web, reviews it, sets priority, and assigns the technician.
3. The assigned technician starts work in Flutter, adds a progress note, and completes the job with a note and an after photo.
4. The requester sees the completion in Flutter, opens the timeline and evidence, and acknowledges the repair.
5. The administrator closes the request. Verify the final status in Flutter and check that the web history, audit, notifications, and reports reflect the transaction.

The first implementation task is to restore the technician controls and run this sequence with one synthetic request. Fix workflow failures while the steps are easy to reproduce, then repeat the sequence on the signed release against the deployed backend.
