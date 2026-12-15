# Deployment and Android release plan

Select host and permitted budget with the student in Phase 15. Plan a production Django server behind HTTPS with environment configuration, a least-privileged PostgreSQL account and persistent private media. Serve collected static files with the hosting stack. Serve authorized short-lived media responses through a controlled route. Maintain off-host PostgreSQL and media backups and rehearse restore on a separate environment.

1. Provision approved resources, set production hosts and trusted origins, disable debug, configure secure cookies and store credentials outside the repository.
2. Build and deploy from a known revision, back up existing production data, migrate, collect static assets, verify health, login, API schema access rules and private media permissions.
3. Pass the deployed HTTPS API URL as `--dart-define=FIXORA_API_URL=<url>` when building Flutter. Store the Android release keystore privately and document recovery ownership. Supply `storeFile`, `storePassword`, `keyAlias`, and `keyPassword` in the ignored `mobile/android/key.properties` file. Resolve relative keystore paths from `mobile/android`. Without that file Gradle produces an unsigned release artifact. Verify the release certificate before recording the APK version, revision and checksum.
4. Install the APK on an Android device and run A14. Confirm phone-to-server access over HTTPS and persist a sample transaction.
5. Publish the approved distribution artifact and guides, and record checks. If application deployment fails, revert to a known compatible release. For incompatible schema changes, use the tested database recovery plan with downtime and data-loss impact reviewed first.

Decisions still open include host, domain, budget, secure media backend, backup schedule and APK distribution channel. No hosting has been provisioned.
