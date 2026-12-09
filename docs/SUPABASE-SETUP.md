# Supabase connection

The app is fully usable in local demo mode before you create a project.

1. Create a new Supabase project for this app. A separate project from ELEC 3 is recommended
   so account roles and confirmation settings remain independent. Tables are prefixed
   `folio_` as an additional separation measure.
2. Run `supabase/schema.sql` once in the project's SQL Editor. Use a fresh database;
   this is an initial schema, not a destructive or idempotent upgrade script.
   Next apply `supabase/migrations/002-pipeline.sql` for private pipeline run reports
and `supabase/migrations/003-sessions.sql` for private durable login sessions.
Follow DEPLOYMENT-HANDOFF.md to set the restricted session role password and SESSION_DATABASE_URL.
3. Copy `.env.example` to `.env` and fill in your project URL and publishable/anon key:

   ```dotenv
   DATA_MODE=supabase
   HOST=127.0.0.1
   PORT=5000
   SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   SUPABASE_PUBLISHABLE_KEY=YOUR_PUBLISHABLE_OR_ANON_KEY
   SECRET_KEY=REPLACE_WITH_A_LONG_RANDOM_VALUE
   SESSION_DATABASE_URL=YOUR_RESTRICTED_SESSION_ROLE_POOLER_URL
   COOKIE_SECURE=0
   ```

4. Generate your own secret locally with:

   ```powershell
   .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
   ```

   Paste it into your local `.env`. Do not commit or share that file. Never use a
   Supabase service-role/secret key; this app deliberately uses authenticated user access.
5. Set the Supabase Auth Site URL to `http://127.0.0.1:5000/login`. Add that origin/path
   to the allowed redirect configuration. For deployment, use your actual HTTPS domain.
6. Restart the app. Under Sign in, expand **New here? Create an instructor account**.
   Enter email/password and your full name, then Create account. If email confirmation is
   enabled, finish the confirmation link, return to the app and sign in with email/password.
7. All new users become instructors. A project administrator may promote a trusted chair
   in SQL Editor:

   ```sql
   update public.folio_profiles set role='chair' where email='YOUR_TRUSTED_CHAIR_EMAIL';
   ```

   A normal user cannot promote themselves through signup metadata or update their role
   through the public API. Confirm the email before running this command.
8. Add questions through the interface, import the CSV template, or open `supabase/seed.sql`,
   replace `REPLACE_WITH_INSTRUCTOR_EMAIL` with the registered instructor's email and run it.
   The optional seed adds 36 Python MCQs and one blueprint; it does not create Auth users.
9. Use two instructor accounts and the chair account to test the permissions below before
   putting real exams into the app.

## Access model

- No unauthenticated database reads. Exams and answer keys are not public listings.
- Instructor reads only their own questions, blueprints and exams.
- Chair reads all of those for review. New data is still created under the chair's own ID.
- Question updates are restricted to their owner and specific editable columns.
- Saved exam rows have no normal-client update or delete grant.
- The server verifies the Auth user with Supabase before trusting their identity.
- Access/refresh tokens are stored in the private PostgreSQL server-side session table. The signed,
  HttpOnly browser cookie contains only an opaque session ID and CSRF token, not those tokens.
- Tokens are refreshed server-side. Login expires after eight hours; sign in again afterward.

Local demo and cloud data are separate. Switching DATA_MODE does not migrate questions,
users, sessions, tests or history automatically.

## Troubleshooting

- **Empty bank:** add questions or run the optional seed for your real account.
- **No profile / repeated login:** apply the Auth trigger before registering. Auth users
  created before the schema need their missing profile created by an administrator.
- **Database error:** verify that every schema statement and grant was applied.
- **Email not confirmed:** confirm before signing in. The app does not process browser
  URL fragments as authentication; return to the login form after confirmation.
- **Need more questions:** a specification cell needs its count multiplied by set count
  when disjoint mode is enabled.
- **Secure cookies locally:** leave COOKIE_SECURE=0 for local HTTP; set it to 1 for HTTPS.

For the full presentation dataset, run `python -m scripts.cloud_seed` only on a dedicated
test project with SUPABASE_SEED_SECRET and SEED_CONFIRM=DEDICATED_TEST_PROJECT set locally.
This separate administration command may create test users and promote the fictional chair
accounts. The Flask app never uses that admin credential. Never share the key or commit it.

For Render deployment, follow [DEPLOYMENT-HANDOFF.md](DEPLOYMENT-HANDOFF.md).
Cloud login sessions now use private PostgreSQL storage, not local SQLite.
Demo mode continues to use SQLite locally. Public login abuse controls remain
necessary before broad public use; the classroom login limiter is process-local.
