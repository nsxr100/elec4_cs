begin;
-- Additive migration. Existing instructor accounts and exam snapshots are preserved.
-- Run in Supabase SQL Editor as database administrator before deploying this release.
alter table public.folio_profiles drop constraint if exists folio_profiles_role_check;
alter table public.folio_profiles add constraint folio_profiles_role_check check(role in ('instructor','chair','student'));
create or replace function public.folio_new_user() returns trigger language plpgsql security definer set search_path=public as $$
begin
 insert into folio_profiles(id,name,email,role) values(new.id,left(coalesce(nullif(trim(new.raw_user_meta_data->>'name'),''),'New account'),100),lower(new.email),case when new.raw_user_meta_data->>'role'='student' then 'student' else 'instructor' end);
 return new;
end; $$;
-- Student accounts never read bank items, source exams or their answer keys, even through REST.
create or replace function public.folio_is_teacher() returns boolean language sql stable security definer set search_path=public as $$
 select exists(select 1 from folio_profiles where id=auth.uid() and role in ('instructor','chair'));
$$;
revoke all on function public.folio_is_teacher() from public,anon;
grant execute on function public.folio_is_teacher() to authenticated;
-- Restrictive policy covers SELECT/INSERT/UPDATE, including policies with WITH CHECK only.
do $$ declare t text; begin
 foreach t in array array['folio_questions','folio_blueprints','folio_exams','folio_pipeline_runs'] loop
  if to_regclass('public.'||t) is not null then
   execute format('drop policy if exists folio_teacher_only on public.%I',t);
   execute format('create policy folio_teacher_only on public.%I as restrictive for all to authenticated using(public.folio_is_teacher()) with check(public.folio_is_teacher())',t);
  end if;
 end loop;
end $$;
create table if not exists folio_private.assessment_state(id integer primary key check(id=1),payload jsonb not null default '{}');
insert into folio_private.assessment_state(id) values(1) on conflict do nothing;
revoke all on folio_private.assessment_state from public,anon,authenticated;
-- This runtime role now serves both sessions and private assessment transitions.
grant select,update on folio_private.assessment_state to folio_session_runtime;

commit;
