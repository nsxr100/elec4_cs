# Deployment deliberately deferred

No live URL has been created. Create/configure Supabase, apply schema.sql followed by numbered migrations, configure the local .env fields, run cloud seed only on a dedicated test project, verify Auth/RLS using multiple roles, and then choose a host. Test the primary workflow and external API from the live URL. Place that URL in the README, GitHub About and sign-up sheet Remarks. Never label simulated features Live.

Cloud server sessions currently use local SQLite. Provide persistent private storage for data/ or replace session persistence before deploying to an ephemeral filesystem. Configure SECRET_KEY and secure cookies. Run a production WSGI server; do not use python -m http.server for the backend.