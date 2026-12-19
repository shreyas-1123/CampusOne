# CampusOne

CampusOne is a Django application for managing students and academic records.

## Local setup

Use Python 3.12 or newer.

```powershell
.\setup.ps1
```

The setup script installs dependencies, applies migrations, and checks for an
existing superuser. If none exists, it prompts for one with Django's
`createsuperuser` command; it then collects static files. It uses the database
configured in `.env`; the example environment defaults to SQLite. When using
MySQL, configure its connection values and make sure the database is available
before running setup. Start the app with
`.\venv\Scripts\python.exe manage.py runserver`.

For local demonstrations, create the three role-specific demo accounts with
`python manage.py setup_demo_accounts`. This command is available only when
`DJANGO_DEBUG=true`; it does not reset or overwrite existing user passwords.
The application login pages are `/admin/login/`, `/teacher/login/`, and
`/student/login/`; their protected dashboards are `/admin/dashboard/`,
`/teacher/dashboard/`, and `/student/dashboard/`. Students can create accounts
from the student login page. New accounts are not automatically linked to
academic records; an administrator must associate each account with an existing
student record. Admin and teacher accounts are provisioned by campus staff;
public registration cannot grant privileged roles.

The demo credentials (`admin` / `admin123`, `teacher` / `teacher123`, and
`student` / `student123`) are shown only when `DJANGO_DEBUG=true` and are for
local demonstrations only. Never enable debug mode or use these accounts in
production. To associate the local student demo account with an existing
student record, pass its primary key with
`python manage.py setup_demo_accounts --student-id <id>`.

Google sign-in is enabled when both `GOOGLE_OAUTH_CLIENT_ID` and
`GOOGLE_OAUTH_CLIENT_SECRET` are set. To configure it:

1. Create a Google OAuth client with application type **Web application** and
   configure the OAuth consent screen.
2. Add this local authorized redirect URI:
   `http://127.0.0.1:8000/accounts/google/login/callback/`
3. Add the matching production redirect URI in Google Cloud Console, then put
   the client ID and secret in `.env` or the hosting provider's secret store.
   The Google button appears only when both values are present.
4. Add test users to the consent screen while the app is in testing mode.

The Google sign-in flow creates student-role accounts; it does not grant staff
privileges or link a student record. Password-reset email is not configured;
set up a trusted email provider before offering password recovery.

## Production deployment

1. Copy `.env.example` to `.env` and replace the secret, host, and database
   placeholders. The `.env` file is git-ignored.
2. Set `DJANGO_DEBUG=false`, a unique secret `DJANGO_SECRET_KEY`, and
   `DJANGO_ALLOWED_HOSTS` to the exact public host names.
3. Configure `DB_ENGINE=mysql` and the `DB_NAME`, `DB_USER`, `DB_PASSWORD`,
   `DB_HOST`, and `DB_PORT` values. Do not use the development SQLite database
   for a multi-instance production deployment.
4. Configure HTTPS and set `DJANGO_CSRF_TRUSTED_ORIGINS` to the HTTPS origins.
   `DJANGO_SECURE_SSL_REDIRECT` and secure session/CSRF cookies are enabled by
   default when debug mode is off. If TLS terminates at a reverse proxy, set
   `DJANGO_TRUST_X_FORWARDED_PROTO=1` only when that proxy overwrites the
   `X-Forwarded-Proto` header on inbound requests.
5. Run `./setup.sh` after configuring the production database. It applies
   migrations, interactively creates the initial superuser, and collects static
   files. To create a user later, run `python manage.py createsuperuser`.
6. Serve the WSGI application with a production server, for example:

   ```sh
   gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000}
   ```

Keep production secrets in the hosting provider's environment configuration,
not in source control.

Before release, run `python manage.py check --deploy` with the production
environment configured and resolve any deployment-check warnings applicable to
the hosting topology.
