-- Folio: ELEC 4 CS-10. Run once in a NEW Supabase project.
-- folio_ prefixes keep these tables separate from other applications.
create table public.folio_profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  name text not null check(char_length(name) between 1 and 100),
  email text not null unique,
  role text not null default 'instructor' check(role in ('instructor','chair'))
);
create function public.folio_new_user() returns trigger language plpgsql security definer set search_path=public as $$
begin
  insert into folio_profiles(id,name,email,role) values(new.id,left(coalesce(nullif(trim(new.raw_user_meta_data->>'name'),''),'New instructor'),100),lower(new.email),'instructor');
  return new;
end; $$;
create trigger folio_auth_signup after insert on auth.users for each row execute function public.folio_new_user();
create function public.folio_is_chair() returns boolean language sql stable security definer set search_path=public as $$
  select exists(select 1 from folio_profiles where id=auth.uid() and role='chair');
$$;
revoke all on function public.folio_new_user() from public,anon,authenticated;
revoke all on function public.folio_is_chair() from public,anon;
grant execute on function public.folio_is_chair() to authenticated;
create table public.folio_questions (
  id uuid primary key default gen_random_uuid(), owner_id uuid not null references folio_profiles(id),
  topic text not null check(char_length(trim(topic)) between 1 and 80),
  difficulty text not null check(difficulty in ('easy','medium','hard')),
  prompt text not null check(char_length(trim(prompt)) between 1 and 2000),
  options jsonb not null check(jsonb_typeof(options)='array' and jsonb_array_length(options)=4),
  correct integer not null check(correct between 0 and 3),
  explanation text not null default '' check(char_length(explanation)<=1000),
  active boolean not null default true, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create unique index folio_questions_prompt_owner on folio_questions(owner_id,lower(trim(prompt)));
create index on folio_questions(owner_id,topic,difficulty);
create table public.folio_blueprints (
  id uuid primary key default gen_random_uuid(), owner_id uuid not null references folio_profiles(id),
  title text not null check(char_length(title) between 1 and 100), description text not null default '' check(char_length(description)<=500),
  specification jsonb not null check(jsonb_typeof(specification)='array' and jsonb_array_length(specification) between 1 and 30),
  created_at timestamptz not null default now()
);
create table public.folio_exams (
  id uuid primary key default gen_random_uuid(), owner_id uuid not null references folio_profiles(id),
  title text not null check(char_length(title) between 1 and 120), course text not null check(char_length(course) between 1 and 100),
  instructions text not null default '' check(char_length(instructions)<=1000), duration integer not null check(duration between 5 and 240),
  points integer not null check(points between 1 and 10),
  specification jsonb not null check(jsonb_typeof(specification)='array' and jsonb_array_length(specification) between 1 and 30),
  sets jsonb not null check(jsonb_typeof(sets)='array' and jsonb_array_length(sets) between 1 and 4),
  created_at timestamptz not null default now()
);
create index on folio_exams(owner_id,created_at);
create index on folio_blueprints(owner_id);
alter table folio_profiles enable row level security;
alter table folio_questions enable row level security;
alter table folio_blueprints enable row level security;
alter table folio_exams enable row level security;
revoke all on public.folio_profiles,public.folio_questions,public.folio_blueprints,public.folio_exams from anon,authenticated;
grant select on public.folio_profiles,public.folio_questions,public.folio_blueprints,public.folio_exams to authenticated;
grant insert on public.folio_questions,public.folio_blueprints,public.folio_exams to authenticated;
grant update(topic,difficulty,prompt,options,correct,explanation,active) on public.folio_questions to authenticated;
create policy folio_profile_self on folio_profiles for select to authenticated using(id=auth.uid());
create policy folio_questions_read on folio_questions for select to authenticated using(owner_id=auth.uid() or public.folio_is_chair());
create policy folio_questions_add on folio_questions for insert to authenticated with check(owner_id=auth.uid());
create policy folio_questions_edit on folio_questions for update to authenticated using(owner_id=auth.uid()) with check(owner_id=auth.uid());
create policy folio_blueprints_read on folio_blueprints for select to authenticated using(owner_id=auth.uid() or public.folio_is_chair());
create policy folio_blueprints_add on folio_blueprints for insert to authenticated with check(owner_id=auth.uid());
create policy folio_exams_read on folio_exams for select to authenticated using(owner_id=auth.uid() or public.folio_is_chair());
create policy folio_exams_add on folio_exams for insert to authenticated with check(owner_id=auth.uid());
-- Profiles and generated exams have no normal-client update/delete grants.
-- Only the project administrator may promote a trusted chair in SQL Editor:
-- update public.folio_profiles set role='chair' where email='TRUSTED_CHAIR_EMAIL';
