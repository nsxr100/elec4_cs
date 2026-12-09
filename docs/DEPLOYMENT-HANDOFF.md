# Deploy Folio to Render with Supabase

Status: deployment configuration and local tests are ready. No live deployment or
real Supabase connection has been verified. Local demo data is not migrated.

## 1 Prepare Supabase

Create a dedicated Supabase project. In SQL Editor, run in order:

1. supabase/schema.sql (fresh project only; do not rerun over existing tables).
2. supabase/migrations/002-pipeline.sql.
3. supabase/migrations/003-sessions.sql.

Migration 003 creates a private session table and a login role named
folio_session_runtime with access only to that table. In SQL Editor, separately
set a strong generated password for that role:

```sql
ALTER ROLE folio_session_runtime WITH PASSWORD 'YOUR_NEW_RANDOM_PASSWORD';
```

Never commit the real password. Leave folio_private out of the Data API exposed
schemas. Exam data stays in public.folio_* under existing RLS policies.

From Supabase Connect, copy the Shared Pooler SESSION MODE connection string
(IPv4-compatible, port 5432). Change its username to
folio_session_runtime.YOUR_PROJECT_REF and supply the role password you just set.
Percent-encode special characters in the password when constructing a URL.
Do not use the postgres administrator account for runtime session access.

The resulting SESSION_DATABASE_URL has this shape (fake values only):

```text
postgresql://folio_session_runtime.PROJECT_REF:URL_ENCODED_ROLE_PASSWORD@YOUR_POOLER_HOST:5432/postgres?sslmode=require
```

The pooler host and project reference must come from your own Supabase dashboard;
do not guess them. Normal exam API access still uses the publishable/anon key,
not a service-role key. The session database password is a separate restricted
server credential, not your Supabase account password.

## 2 Push the prepared repository

Review the changes and push the branch to GitHub. Do not push .env, local SQLite
files, or any credentials. render.yaml belongs at the repository root. This chat
has prepared files locally; it has not pushed or merged them.

## 3 Create the Render Blueprint

Render dashboard > New > Blueprint > select this repository and the branch with
render.yaml. Review the free web service and supply these prompted secrets:

| Variable | Value |
|---|---|
| SUPABASE_URL | Your HTTPS project URL |
| SUPABASE_PUBLISHABLE_KEY | Project publishable/anon key; never service_role |
| SESSION_DATABASE_URL | Restricted session role Shared Pooler URL above |

The Blueprint sets DATA_MODE=supabase, HOST=0.0.0.0, COOKIE_SECURE=1 and generates
SECRET_KEY. Keep SECRET_KEY stable across redeploys. Render supplies PORT.
Build: pip install -r requirements.txt. Start: python run.py (Waitress).
Health check: /health. No persistent disk is required in this cloud configuration.
The health route checks the app process, not database availability.

For an existing manually created web service, apply these same environment
variables and commands in its settings. Leave root directory blank if cs_py is
the Git repository root; use cs_py only if deploying from a parent repository.

## 4 Configure auth and presentation accounts

Set Supabase Auth Site URL to https://YOUR_SERVICE.onrender.com/login and allow
that redirect. Complete email confirmations when enabled. Register an instructor
and promote only a trusted chair through SQL Editor as described in
SUPABASE-SETUP.md. Verify two instructors cannot read each other's bank and that
chairs cannot edit another owner's records.

The local seed does not populate Supabase. Use scripts/cloud_seed.py only against
a dedicated test project, following SUPABASE-SETUP.md. It requires the separate
administrative seed credential locally; do not add that credential to Render.
The activity requires at least 20 sample users per role and 20 records per main
table. Verify the actual cloud counts before presenting. Use fictional data.

## 5 Verify

Local checks:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Read-only cloud preflight after populating a local ignored .env with the real
cloud variables (COOKIE_SECURE=0 only for local HTTP):

```powershell
.\.venv\Scripts\python.exe -m scripts.check_deployment
```

Then verify on the live URL: /health, register/sign in, question CRUD and owner
isolation, CSV/pipeline imports, blueprints, 1-4 balanced exam sets, answer keys,
student print output, external trivia preview, logout, and login after a redeploy.
Mock tests are not proof of a live cloud connection. Record the real URL in the
README and repository About when it exists.

Render free web services may sleep; open the app before presenting. This code's
login limiter is process-local and uses the direct peer address: enforce public
login abuse controls at the edge before broad public use. Keep one instance for
the class demo. Concurrent refreshes of the same login session are not serialized.
No real payments are involved.

## References

https://render.com/docs/blueprint-spec
https://render.com/docs/free
https://supabase.com/docs/guides/database/connecting-to-postgres
