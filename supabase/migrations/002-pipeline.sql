-- Apply after schema.sql. Pipeline reports stay private to their owner or trusted chair.
create table public.folio_pipeline_runs (
 id uuid primary key default gen_random_uuid(), owner_id uuid not null references folio_profiles(id),
 started_at timestamptz not null, created_at timestamptz not null default now(),
 status text not null check(status in ('done','failed')), stages jsonb not null,
 rejected jsonb not null default '[]', summary jsonb not null default '{}'
);
alter table folio_pipeline_runs enable row level security;
revoke all on folio_pipeline_runs from anon,authenticated;
grant select,insert on folio_pipeline_runs to authenticated;
create policy folio_runs_read on folio_pipeline_runs for select to authenticated using(owner_id=auth.uid() or public.folio_is_chair());
create policy folio_runs_add on folio_pipeline_runs for insert to authenticated with check(owner_id=auth.uid());
