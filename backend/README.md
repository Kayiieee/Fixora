# Fixora development setup

Fixora is a campus facility maintenance system. Django and DRF provide the web and API backend, PostgreSQL stores campus maintenance records, and Flutter provides the Android app. See the [development roadmap](docs/DEVELOPMENT_PLAN.md) and [current progress](docs/PROJECT_PROGRESS.md).

## Backend on Windows

Run these commands from the backend directory. The existing environment was checked with Python 3.14.10, Django 6.1.3, DRF 3.18.3 and Psycopg 3.3.9. The pinned `requirements.txt` is the installation source. Use the same Python minor version for this baseline and verify dependencies and Django checks before upgrading.

```powershell
py -3.14 -m venv .venv
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
& .\.venv\Scripts\python.exe -m pip check
Copy-Item .env.example .env
```

Run the copy command only when `.env` does not already exist. If reusing the existing `venv`, point the commands at `.\venv\Scripts\python.exe`. A virtual environment keeps the project's packages separate from other Python installations.

Generate a local Django key with the following command. Put the result in `DJANGO_SECRET_KEY` in your private `.env`. Keep that file local. Process environment variables take precedence over the file.

```powershell
& .\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
& .\.venv\Scripts\python.exe manage.py check
& .\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

The settings use PostgreSQL. Set `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` for your local Fixora database. Phase 3 configures the project database and adds the custom user model before the first migration. Until then, `manage.py check` verifies settings, and a database-backed server may report missing database access or unapplied migrations. Leave the existing SQLite file in place. Once Phase 3 is verified, open `http://127.0.0.1:8000/admin/` to check the admin sign-in page.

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

## Git

Run `git status --short --branch` and `git remote -v` from this directory to inspect the parent repository. The development branch tracks `origin/develop` in the [private Fixora repository](https://github.com/Kayiieee/Fixora). The setup keeps local databases, environments, generated caches and signing material out of Git.
