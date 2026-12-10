# Fixora mobile Phase 1 baseline

**December 10, 2026 · Repository revision `31b3bd8`**

Phase 1 measured the existing installation and checked the current API and web workflow. The phone used the installed Fixora 1.0.0 debug APK, version code 1, on a physical vivo V2520 running Android 16. The installed file matched the local APK by SHA-256. The APK build revision is unavailable, so `31b3bd8` identifies the source and backend used for this review.

- APK SHA-256 `7214895a7cebba42ed410873abc55320b4671006b48e49885d012c7f4c3138e9`
- Android connected to a temporary localhost server through USB reverse on port 8126. Tests used an isolated PostgreSQL database, private media directory, and synthetic accounts.
- The measurement fixture contained 100 requester records, 30 technician assignment records, 45 notifications per role, and a four-photo evidence gallery. The independent workflow check added a separate request.
- The current-revision baseline also includes 65 passing Django tests, one passing Flutter widget test for sign-in validation, and six informational Dart analyzer findings. [Testing plan](TESTING_PLAN.md)

## Measurements

| Check | Baseline |
| --- | --- |
| Cold launch on Android | Five successful `am start -W -S` runs measured 6,454, 5,927, 5,169, 5,134, and 5,166 ms. Median **5,169 ms**. These are Android activity startup measurements for the debug APK. |
| Requester list on Android | The initial request-list response was **6,358 bytes** for 20 of 100 entries. Its server duration was **337.5 ms** in the observed phone run. |
| Requester notifications on Android | The initial response was **2,800 bytes** for 20 of 45 notifications. Its server duration was **267.1 ms** in the observed phone run. |
| Technician queue and notification counts | The dashboard displayed **20 assigned tasks** and **20 unread notifications**. The API supplied continuation pages for both lists. The home counts represented the items loaded from the first page. |
| Four-photo evidence gallery on Android | The gallery requested four originals without selecting a full-size image. One download of each totaled **5,502,196 bytes**. During the observed gallery interaction, including an orientation change, it requested three originals again. Seven image responses transferred **9,744,432 bytes** in total. |
| Requester restart with added latency | The app restored the synthetic session and fetched reference data, requests, and notifications with **400 ms** of added server delay per GET. The request and notification responses took **593.2 ms** and **553.5 ms** on the server. The cold activity launch measured **6,088 ms**. This scenario isolates added response latency. Throughput limits and disconnection are separate checks. |

Loopback API timings below use 12 sequential requests per route after login. Each value includes local HTTP round-trip time. These timings are separate from the phone's server durations and do not measure Flutter rendering.

| Endpoint | First page / total | Response body | Median | Maximum |
| --- | ---: | ---: | ---: | ---: |
| Requester requests | 20 / 100 | 6,358 B | 188.4 ms | 334.1 ms |
| Requester notifications | 20 / 45 | 2,800 B | 136.6 ms | 188.9 ms |
| Technician requests | 20 / 30 | 6,338 B | 203.7 ms | 225.9 ms |
| Technician notifications | 20 / 45 | 2,880 B | 123.4 ms | 162.3 ms |

## Workflow observations

- **Physical Android requester.** Signed in, opened the request list and an existing synthetic request, loaded protected photos, restored the session with the added latency, and signed out.
- **Physical Android technician.** Signed in, opened a seeded assigned task, and scrolled past the task list to reach its actions. Start Work returned HTTP 200. The Start Work button stayed enabled. Entering a progress note left Save Progress disabled. This run stopped at the progress action, so it did not verify mobile note submission, completion, or requester acknowledgment.
- **Backend and web control transaction.** A separate synthetic request went from Submitted through Closed using real Django web forms for review, priority, assignment, and closure, and DRF HTTP calls for submission, technician work, completion evidence, and requester acknowledgment. The history contained all six lifecycle states. An unrelated requester received HTTP 404 when attempting to retrieve the gallery evidence.

## Acceptance checks for the combined mobile update

1. Reuse the fixtures and repeat the five cold launches. Record the debug comparison separately from performance measurements on an internal profile or release build. Capture screen-ready timing separately from Android activity startup.
2. Verify one shared session refresh, an expired-session sign-in path, and account switching with no visible state from the previous account.
3. From a selected task, verify that Start Work disappears when the request becomes In Progress and that typing a valid progress note enables Save Progress. Complete the task with a photo and confirm that the requester can acknowledge it on Android.
4. Verify that every fixture entry is reachable across pages, aggregate counts reflect the full scope or are clearly identified as loaded counts, and the gallery transfers smaller previews without fetching originals before selection.
5. Verify camera capture, cancellation, a restored account-specific draft, and explicit submission on a physical Android device. Include these checks with the complete A13 workflow and the A14 signed release checks. [Testing plan](TESTING_PLAN.md)

Deliver the app changes together after all optimization phases pass. Phase 1 used the existing installed APK.
