-- Private server-side sessions; never expose this schema through the Data API.
-- Apply as the project database administrator in Supabase SQL Editor.
create schema if not exists folio_private;
revoke all on schema folio_private from public, anon, authenticated;
create table if not exists folio_private.auth_sessions (
    id text primary key,
    payload jsonb not null,
    expires_at timestamptz not null
);
create index if not exists folio_session_expiry on folio_private.auth_sessions(expires_at);
revoke all on folio_private.auth_sessions from public, anon, authenticated;
do $$ begin
    if not exists (select 1 from pg_roles where rolname='folio_session_runtime') then
        create role folio_session_runtime login;
    end if;
end $$;
grant usage on schema folio_private to folio_session_runtime;
grant select, insert, update, delete on folio_private.auth_sessions to folio_session_runtime;
-- Set a unique strong password separately in SQL Editor before connecting:
-- ALTER ROLE folio_session_runtime WITH PASSWORD 'YOUR_NEW_RANDOM_PASSWORD';
-- Do not commit the real password. This role needs no grants on public tables.
