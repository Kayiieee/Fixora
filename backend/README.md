# Fixora development setup

Fixora is a campus facility maintenance system. Django and DRF provide the web and API backend, PostgreSQL stores campus maintenance records, and Flutter provides the Android app. See the [development roadmap](docs/DEVELOPMENT_PLAN.md) and [current progress](docs/PROJECT_PROGRESS.md).

## Backend on Windows

Run these commands from the backend directory. The existing environment was checked with Python 3.14.10, Django 6.1.3, DRF 3.18.3 and Psycopg 3.3.9. The pinned `requirements.txt` is the installation source. Use the same Python minor version for this baseline and verify dependencies and Django checks before upgrading.

```powershell
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m pip check
if (!(Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

If reusing the existing `venv`, point the commands at `.\venv\Scripts\python.exe`. A virtual environment keeps the project's packages separate from other Python installations.

If your private `.env` has a blank `DJANGO_SECRET_KEY`, generate a local key and put the result there. Keep that file local. Process environment variables take precedence over the file.

```powershell
& .\.venv\Scripts\python.exe -c "from secrets import token_urlsafe; print(token_urlsafe(48))"
```

### PostgreSQL and Django startup

On this machine a dedicated development cluster was initialized at `.postgresql/data` on loopback port `53716`. The cluster and private credentials are ignored by Git. Start it from the backend directory when needed and stop it when finished.

```powershell
$fixoraPostgres = 'C:/Program Files/PostgreSQL/19/bin/pg_ctl.exe'
& $fixoraPostgres -D .postgresql/data -l .postgresql/postgresql.log -w start
# When finished with Django and any tests:
& $fixoraPostgres -D .postgresql/data -m fast -w stop
```

On another machine, create an empty PostgreSQL database and a role that owns it. Set the `POSTGRES_*` variables in your private `.env` for that database. For the default Django test runner, a local development role needs permission to create and remove the test database. The workspace cluster grants its application role `CREATEDB` for this purpose. Keep the existing SQLite file separate. Apply the initial migrations to the empty PostgreSQL database and start the Django server.

```powershell
& .\.venv\Scripts\python.exe manage.py check
& .\.venv\Scripts\python.exe manage.py migrate
& .\.venv\Scripts\python.exe manage.py seed_demo_data
& .\.venv\Scripts\python.exe manage.py createsuperuser
& .\.venv\Scripts\python.exe manage.py test
& .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

Use your locally chosen superuser credentials at `http://127.0.0.1:8000/admin/`. The optional seed command requires `DJANGO_DEBUG=True` and safely repeats without duplicating the three password-disabled demo users or facility references.

Run `manage.py seed_demo_requests` in development to add 20 fictional campus maintenance cases across all six request statuses. It creates the standard demo users and facility references as needed and includes clearly labeled synthetic evidence. Rerunning the command skips existing seed cases and preserves edits.

The administrator website sign-in is at `http://127.0.0.1:8000/accounts/login/`. A maintenance administrator can sign in there and edit their display name. The Django administration site uses Django staff privileges. For mobile sign-in, refresh, logout and profile requests, see the [API contract](docs/API_SPECIFICATION.md).

To enable **Use demo account** on the development sign-in page, run `manage.py seed_demo_data`, set `FIXORA_DEMO_ADMIN_PASSWORD` in `.env` to a password dedicated to the demo, and restart Django. Anyone who can open that sign-in page can use the demo administrator while `DJANGO_DEBUG=True`.

### Web styles

Django serves the compiled Tailwind stylesheets from `maintenance/static/maintenance/`.
After editing templates or the sources in `styles/`, regenerate both stylesheets from the backend directory and include them with your changes.

```powershell
npm.cmd ci
npm.cmd run build:css
```

## Android tooling

The Android-only Flutter starter is in the sibling `mobile` directory. The checked SDK is Flutter 3.50.1 stable with Dart 3.14.0. The Gradle build uses Android SDK Platform 36 and NDK 28.2.13676358. Flutter Doctor reported that Android SDK Command-line Tools were absent, which prevents it from checking license status. For SDK command-line management, install **Android SDK Command-line Tools (latest)** from Android Studio's SDK Manager and review the licenses with `flutter doctor --android-licenses`. From this backend directory:

```powershell
Set-Location ../mobile
flutter doctor -v
flutter pub get
flutter analyze
flutter test
flutter build apk --debug
```

With `DJANGO_DEBUG=True`, the sign-in page offers **Download APK** once `mobile/build/app/outputs/flutter-apk/app-debug.apk` exists. The default Flutter API URL targets the Android emulator. For another device, build with `--dart-define=FIXORA_API_URL=<reachable API URL>` including the trailing `/api/v1/`. The local USB setup uses `http://127.0.0.1:8126/api/v1/`, Django on port `8126`, and `adb reverse tcp:8126 tcp:8126`.

On Vercel, publish the signed APK to static hosting and set `FIXORA_ANDROID_APK_URL` to its HTTPS download URL. On a server with local files, `FIXORA_ANDROID_APK_PATH` can be an absolute path or relative to `backend/`.

## Git

Run `git status --short --branch` and `git remote -v` from this directory to inspect the parent repository. The development branch tracks `origin/develop` in the [private Fixora repository](https://github.com/Kayiieee/Fixora). The setup keeps local databases, environments, generated caches and signing material out of Git.
