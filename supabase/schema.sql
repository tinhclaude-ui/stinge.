-- =====================================================================
-- Stinge database schema (Supabase / Postgres)
-- Phase 2: real accounts, invites, profiles, likes, matches, chat,
-- coffee chats, blocking and reporting.
--
-- Run this whole file once in the Supabase SQL editor of a NEW project.
-- Every table has Row Level Security on: the browser can only read or
-- change what the policies below allow. Rules that must never be
-- skipped (invite codes, the 10-likes limit, matching, the coffee
-- unlock) run inside the database, not in the browser.
-- =====================================================================

-- gen_random_uuid() is built into Postgres 13+, so no extension is needed.

-- ---------------------------------------------------------------------
-- Shared lists
-- ---------------------------------------------------------------------
create type public.member_role as enum ('founder', 'investor');

-- Stages, sectors and investor types are checked against these lists.
create or replace function public.valid_stage(s text) returns boolean
language sql immutable set search_path = public as $$ select s in ('Pre-seed','Seed','Series A') $$;

create or replace function public.valid_sectors(a text[]) returns boolean
language sql immutable set search_path = public as $$
  select coalesce(a <@ array['AI','Biotech','Climate','Consumer','Education','Fintech','Hardware','Health']::text[], true)
$$;

create or replace function public.valid_stages(a text[]) returns boolean
language sql immutable set search_path = public as $$
  select coalesce(a <@ array['Pre-seed','Seed','Series A']::text[], true)
$$;

-- ---------------------------------------------------------------------
-- People
-- One row per member. Email and phone stay in Supabase Auth and are
-- never copied here, so other members can't see them.
-- ---------------------------------------------------------------------
create table public.profiles (
  id            uuid primary key references auth.users(id) on delete cascade,
  role          public.member_role not null,
  name          text not null check (char_length(name) between 1 and 80),
  title         text check (char_length(title) <= 80),
  city          text check (char_length(city) <= 80),
  bio           text check (char_length(bio) <= 1000),
  edu           text[] not null default '{}',
  jobs          text[] not null default '{}',
  avatar_url    text,
  invited_by    uuid references public.profiles(id) on delete set null,
  is_admin      boolean not null default false,
  accredited_confirmed_at timestamptz,
  tos_accepted_at timestamptz not null,
  created_at    timestamptz not null default now(),
  check (role <> 'investor' or accredited_confirmed_at is not null),
  check (cardinality(edu) <= 10 and cardinality(jobs) <= 10)
);

-- Investor-only details (an investor is a person or a fund).
create table public.investor_details (
  user_id    uuid primary key references public.profiles(id) on delete cascade,
  kind       text not null default 'Angel'
             check (kind in ('Angel','Angel syndicate','Micro VC','Seed fund')),
  min_check  integer check (min_check between 50 and 1000000),
  max_check  integer check (max_check between 50 and 1000000),
  stages     text[] not null default '{}' check (public.valid_stages(stages)),
  sectors    text[] not null default '{}' check (public.valid_sectors(sectors)),
  looks_for  text check (char_length(looks_for) <= 1000),
  check (min_check is null or max_check is null or min_check <= max_check)
);

-- ---------------------------------------------------------------------
-- Startups and their teams
-- ---------------------------------------------------------------------
create table public.startups (
  id           uuid primary key default gen_random_uuid(),
  owner_id     uuid not null references public.profiles(id) on delete cascade,
  name         text not null check (char_length(name) between 1 and 80),
  line         text check (char_length(line) <= 160),
  stage        text not null default 'Pre-seed' check (public.valid_stage(stage)),
  raise_amount integer check (raise_amount between 50 and 1000000),
  sectors      text[] not null default '{}' check (public.valid_sectors(sectors)),
  city         text check (char_length(city) <= 80),
  traction     text check (char_length(traction) <= 300),
  website      text check (website ~* '^https?://[^\s/]+\.[^\s]+$'),
  created_at   timestamptz not null default now()
);

create table public.startup_members (
  startup_id   uuid not null references public.startups(id) on delete cascade,
  user_id      uuid not null references public.profiles(id) on delete cascade,
  member_title text check (char_length(member_title) <= 80),
  primary key (startup_id, user_id)
);

-- ---------------------------------------------------------------------
-- Invites: 3 per member. created_by is null for codes made by the
-- Stinge team (seeded by an admin).
-- ---------------------------------------------------------------------
create table public.invites (
  code        text primary key check (code ~ '^[A-Z0-9-]{6,20}$'),
  created_by  uuid references public.profiles(id) on delete cascade,
  used_by     uuid unique references public.profiles(id) on delete set null,
  used_at     timestamptz,
  created_at  timestamptz not null default now()
);

-- ---------------------------------------------------------------------
-- Swipes (likes and passes). Founders swipe on investors; investors
-- swipe on startups. week_start is the Monday of the week (Pacific
-- time, for San Francisco), which is what the 10-likes limit counts against.
-- ---------------------------------------------------------------------
create table public.swipes (
  id              bigint generated always as identity primary key,
  from_user       uuid not null references public.profiles(id) on delete cascade,
  target_investor uuid references public.profiles(id) on delete cascade,
  target_startup  uuid references public.startups(id) on delete cascade,
  action          text not null check (action in ('like','pass')),
  week_start      date not null default (date_trunc('week', now() at time zone 'America/Los_Angeles'))::date,
  created_at      timestamptz not null default now(),
  check ((target_investor is null) <> (target_startup is null))
);
create unique index swipes_one_per_investor on public.swipes (from_user, target_investor) where target_investor is not null;
create unique index swipes_one_per_startup  on public.swipes (from_user, target_startup)  where target_startup  is not null;

-- A match is always between one investor and one startup.
create table public.matches (
  id           uuid primary key default gen_random_uuid(),
  investor_id  uuid not null references public.profiles(id) on delete cascade,
  startup_id   uuid not null references public.startups(id) on delete cascade,
  created_at   timestamptz not null default now(),
  -- Set when someone unmatches. The match then disappears for both sides
  -- and can't come back (the unique pair below stops a re-match). The
  -- messages are kept, hidden, so admins can still review a report.
  ended_at     timestamptz,
  ended_by     uuid references public.profiles(id) on delete set null,
  unique (investor_id, startup_id)
);

create table public.match_pins (
  user_id  uuid not null references public.profiles(id) on delete cascade,
  match_id uuid not null references public.matches(id) on delete cascade,
  primary key (user_id, match_id)
);

create table public.messages (
  id         bigint generated always as identity primary key,
  match_id   uuid not null references public.matches(id) on delete cascade,
  sender     uuid not null references public.profiles(id) on delete cascade,
  body       text not null check (char_length(body) between 1 and 2000),
  created_at timestamptz not null default now()
);
create index messages_by_match on public.messages (match_id, created_at);

create table public.coffee_requests (
  id           uuid primary key default gen_random_uuid(),
  match_id     uuid not null references public.matches(id) on delete cascade,
  requested_by uuid not null references public.profiles(id) on delete cascade,
  place        text not null check (place in ('cafe','coworking','video')),
  proposed_at  timestamptz not null,
  status       text not null default 'pending' check (status in ('pending','accepted','declined','cancelled')),
  responded_at timestamptz,
  created_at   timestamptz not null default now()
);
-- Only one open request per match at a time.
create unique index coffee_one_open on public.coffee_requests (match_id) where status in ('pending','accepted');

-- ---------------------------------------------------------------------
-- Safety
-- ---------------------------------------------------------------------
create table public.blocks (
  blocker    uuid not null references public.profiles(id) on delete cascade,
  blocked    uuid not null references public.profiles(id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (blocker, blocked),
  check (blocker <> blocked)
);

create table public.reports (
  id            bigint generated always as identity primary key,
  reporter      uuid not null references public.profiles(id) on delete cascade,
  reported_user uuid references public.profiles(id) on delete set null,
  reported_startup uuid references public.startups(id) on delete set null,
  reason        text not null check (reason in ('fake_profile','false_information','harassment','inappropriate_language','scam','spam','other')),
  details       text check (char_length(details) <= 2000),
  status        text not null default 'open' check (status in ('open','reviewing','closed')),
  created_at    timestamptz not null default now(),
  check (reported_user is not null or reported_startup is not null)
);

-- =====================================================================
-- Helper functions (security definer = run with the database's rights,
-- so they can check rules across tables the caller can't fully see)
-- =====================================================================
create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = public as $$
  select coalesce((select is_admin from profiles where id = auth.uid()), false)
$$;

-- Has the current user joined (made a profile)?
create or replace function public.is_member() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from profiles where id = auth.uid())
$$;

create or replace function public.my_role() returns public.member_role
language sql stable security definer set search_path = public as $$
  select role from profiles where id = auth.uid()
$$;

-- Is the current user on this match (the investor, or on the startup's team)?
create or replace function public.in_match(m uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (
    select 1 from matches x
    where x.id = m and x.ended_at is null and (
      x.investor_id = auth.uid()
      or exists (select 1 from startup_members sm where sm.startup_id = x.startup_id and sm.user_id = auth.uid())
    )
  )
$$;

-- Has either side of a pair blocked the other? Only answers for pairs that
-- include the caller, so nobody can look up who blocked whom.
create or replace function public.blocked_between(a uuid, b uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select auth.uid() in (a, b)
     and exists (select 1 from blocks where (blocker = a and blocked = b) or (blocker = b and blocked = a))
$$;

-- Is the current user blocked from (or blocking) anyone on this startup's team?
create or replace function public.blocked_with_startup(s uuid) returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from startup_members sm where sm.startup_id = s and public.blocked_between(auth.uid(), sm.user_id))
$$;

create or replace function public.likes_left() returns integer
language sql stable security definer set search_path = public as $$
  select greatest(0, 10 - (select count(*)::int from swipes
    where from_user = auth.uid() and action = 'like'
      and week_start = (date_trunc('week', now() at time zone 'America/Los_Angeles'))::date))
$$;

-- =====================================================================
-- Joining: the only way to create a profile. Checks the invite code,
-- links you to whoever invited you, and gives you 3 invites of your own.
-- =====================================================================
create or replace function public.join_stinge(
  invite_code text, p_role public.member_role, p_name text,
  accepted_terms boolean, accredited boolean default false
) returns setof public.invites
language plpgsql security definer set search_path = public as $$
declare
  inv invites;
  i int;
begin
  if auth.uid() is null then raise exception 'Please sign in first.'; end if;
  if exists (select 1 from profiles where id = auth.uid()) then raise exception 'You already have a profile.'; end if;
  if not accepted_terms then raise exception 'You need to agree to the Terms of Service.'; end if;
  if p_role = 'investor' and not accredited then raise exception 'Investors must confirm accredited status.'; end if;

  select * into inv from invites where code = upper(trim(invite_code)) for update;
  if not found or inv.used_by is not null then raise exception 'That invite code is not valid.'; end if;

  insert into profiles (id, role, name, invited_by, tos_accepted_at, accredited_confirmed_at)
  values (auth.uid(), p_role, trim(p_name), inv.created_by, now(), case when p_role = 'investor' then now() end);

  if p_role = 'investor' then insert into investor_details (user_id) values (auth.uid()); end if;

  update invites set used_by = auth.uid(), used_at = now() where code = inv.code;

  for i in 1..3 loop
    insert into invites (code, created_by)
    values ('STG-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8)), auth.uid());
  end loop;

  return query select * from invites where created_by = auth.uid() order by created_at;
end $$;

-- Owners of a new startup are added to its team automatically.
create or replace function public.add_owner_to_team() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into startup_members (startup_id, user_id, member_title)
  values (new.id, new.owner_id, (select title from profiles where id = new.owner_id))
  on conflict do nothing;
  return new;
end $$;
create trigger startups_add_owner after insert on public.startups
for each row execute function public.add_owner_to_team();

-- Only founders can own startups.
create or replace function public.check_startup_owner() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (select role from profiles where id = new.owner_id) <> 'founder' then
    raise exception 'Only founders can create a startup.';
  end if;
  return new;
end $$;
create trigger startups_owner_is_founder before insert or update of owner_id on public.startups
for each row execute function public.check_startup_owner();

-- =====================================================================
-- Swipe rules: right direction, no blocked people, 10 likes a week.
-- =====================================================================
create or replace function public.check_swipe() returns trigger
language plpgsql security definer set search_path = public as $$
declare r public.member_role;
begin
  select role into r from profiles where id = new.from_user;
  if r = 'founder' and new.target_investor is null then raise exception 'Founders swipe on investors.'; end if;
  if r = 'investor' and new.target_startup is null then raise exception 'Investors swipe on startups.'; end if;
  if new.target_investor is not null and (select role from profiles where id = new.target_investor) <> 'investor' then
    raise exception 'That profile is not an investor.';
  end if;
  if new.target_investor is not null and public.blocked_between(new.from_user, new.target_investor) then
    raise exception 'You can''t interact with this profile.';
  end if;
  if new.target_startup is not null and exists (select 1 from startup_members where startup_id = new.target_startup and user_id = new.from_user) then
    raise exception 'You can''t swipe on your own startup.';
  end if;
  if new.action = 'like' and (select count(*) from swipes
      where from_user = new.from_user and action = 'like' and week_start = new.week_start) >= 10 then
    raise exception 'You''ve used all 10 likes this week. They reset on Monday.';
  end if;
  return new;
end $$;
create trigger swipes_check before insert on public.swipes
for each row execute function public.check_swipe();

-- When both sides like each other, make a match.
--  * An investor likes a startup, and someone on that startup's team
--    already liked the investor -> match.
--  * A founder likes an investor, and the investor already liked one of
--    the founder's startups -> match for that startup.
create or replace function public.make_match() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if new.action <> 'like' then return new; end if;

  if new.target_startup is not null then
    if exists (select 1 from swipes s join startup_members sm on sm.user_id = s.from_user
               where sm.startup_id = new.target_startup and s.target_investor = new.from_user and s.action = 'like') then
      insert into matches (investor_id, startup_id) values (new.from_user, new.target_startup) on conflict do nothing;
    end if;
  else
    insert into matches (investor_id, startup_id)
    select new.target_investor, sm.startup_id
    from startup_members sm
    join swipes s on s.from_user = new.target_investor and s.target_startup = sm.startup_id and s.action = 'like'
    where sm.user_id = new.from_user
    on conflict do nothing;
  end if;
  return new;
end $$;
create trigger swipes_match after insert on public.swipes
for each row execute function public.make_match();

-- =====================================================================
-- Messages: only people on the match, and not after a block.
-- =====================================================================
create or replace function public.check_message() returns trigger
language plpgsql security definer set search_path = public as $$
declare m matches;
begin
  select * into m from matches where id = new.match_id;
  if new.sender = m.investor_id then
    if public.blocked_with_startup(m.startup_id) then raise exception 'You can''t message this match.'; end if;
  elsif public.blocked_between(new.sender, m.investor_id) then
    raise exception 'You can''t message this match.';
  end if;
  return new;
end $$;
create trigger messages_check before insert on public.messages
for each row execute function public.check_message();

-- =====================================================================
-- Coffee chats: unlock after each side sends 3 messages of 20+
-- characters. The other side must accept.
-- =====================================================================
create or replace function public.coffee_unlocked(m uuid) returns boolean
language sql stable security definer set search_path = public as $$
  with x as (select investor_id, startup_id from matches where id = m)
  select public.in_match(m) and
    (select count(*) from messages, x where match_id = m and sender = x.investor_id and char_length(body) >= 20) >= 3
    and
    (select count(*) from messages, x where match_id = m and sender <> x.investor_id and char_length(body) >= 20) >= 3
$$;

create or replace function public.check_coffee() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if not public.coffee_unlocked(new.match_id) then
    raise exception 'Coffee chats unlock after you each send 3 messages of 20+ characters.';
  end if;
  if new.proposed_at < now() then raise exception 'Pick a time in the future.'; end if;
  return new;
end $$;
create trigger coffee_check before insert on public.coffee_requests
for each row execute function public.check_coffee();

-- Accept or decline (the other side), or cancel (the person who asked).
create or replace function public.respond_coffee(request_id uuid, answer text) returns public.coffee_requests
language plpgsql security definer set search_path = public as $$
declare c coffee_requests;
begin
  select * into c from coffee_requests where id = request_id for update;
  if not found or not public.in_match(c.match_id) then raise exception 'Coffee request not found.'; end if;
  if c.status <> 'pending' and not (answer = 'cancelled' and c.status = 'accepted') then
    raise exception 'This request has already been answered.';
  end if;
  if answer in ('accepted','declined') and c.requested_by = auth.uid() then
    raise exception 'The other person needs to answer this request.';
  end if;
  if answer = 'cancelled' and c.requested_by <> auth.uid() and c.status = 'pending' then
    raise exception 'Only the person who asked can cancel. You can decline instead.';
  end if;
  if answer not in ('accepted','declined','cancelled') then raise exception 'Unknown answer.'; end if;
  update coffee_requests set status = answer, responded_at = now() where id = request_id returning * into c;
  return c;
end $$;

-- Unmatch: ends the conversation for both sides, for good. Cancels any
-- open coffee chat and removes pins.
create or replace function public.unmatch(match_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.in_match(match_id) then raise exception 'Match not found.'; end if;
  update matches set ended_at = now(), ended_by = auth.uid() where id = match_id;
  update coffee_requests set status = 'cancelled', responded_at = now()
   where coffee_requests.match_id = unmatch.match_id and status in ('pending','accepted');
  delete from match_pins where match_pins.match_id = unmatch.match_id;
end $$;

-- =====================================================================
-- Discover feeds (respect blocks and skip anyone you already swiped)
-- =====================================================================
create or replace function public.discover_investors(max_rows int default 20)
returns table (id uuid, name text, title text, city text, bio text, edu text[], jobs text[], avatar_url text,
               invited_by_name text, kind text, min_check int, max_check int, stages text[], sectors text[], looks_for text)
language sql stable security definer set search_path = public as $$
  select p.id, p.name, p.title, p.city, p.bio, p.edu, p.jobs, p.avatar_url,
         coalesce(ib.name, 'the Stinge team'), d.kind, d.min_check, d.max_check, d.stages, d.sectors, d.looks_for
  from profiles p
  join investor_details d on d.user_id = p.id
  left join profiles ib on ib.id = p.invited_by
  where public.my_role() = 'founder'
    and p.id <> auth.uid()
    and not public.blocked_between(auth.uid(), p.id)
    and not exists (select 1 from swipes s where s.from_user = auth.uid() and s.target_investor = p.id)
  order by p.created_at
  limit max_rows
$$;

create or replace function public.discover_startups(max_rows int default 20)
returns setof public.startups
language sql stable security definer set search_path = public as $$
  select st.* from startups st
  where public.my_role() = 'investor'
    and not public.blocked_with_startup(st.id)
    and not exists (select 1 from swipes s where s.from_user = auth.uid() and s.target_startup = st.id)
  order by st.created_at
  limit max_rows
$$;

-- =====================================================================
-- Admin tools
-- =====================================================================
-- Clears the caller's own swipes and matches so a demo can be shown
-- again. Admins only.
create or replace function public.admin_reset_my_demo() returns void
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'Admins only.'; end if;
  delete from matches where investor_id = auth.uid()
     or startup_id in (select startup_id from startup_members where user_id = auth.uid());
  delete from swipes where from_user = auth.uid();
end $$;

-- Makes invite codes from "the Stinge team". Admins only.
create or replace function public.admin_make_invites(how_many int default 5) returns setof public.invites
language plpgsql security definer set search_path = public as $$
declare i int;
begin
  if not public.is_admin() then raise exception 'Admins only.'; end if;
  for i in 1..least(greatest(how_many,1),50) loop
    return query insert into invites (code, created_by)
      values ('STG-' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 8)), null) returning *;
  end loop;
end $$;

-- =====================================================================
-- Row Level Security
-- =====================================================================
alter table public.profiles         enable row level security;
alter table public.investor_details enable row level security;
alter table public.startups         enable row level security;
alter table public.startup_members  enable row level security;
alter table public.invites          enable row level security;
alter table public.swipes           enable row level security;
alter table public.matches          enable row level security;
alter table public.match_pins       enable row level security;
alter table public.messages         enable row level security;
alter table public.coffee_requests  enable row level security;
alter table public.blocks           enable row level security;
alter table public.reports          enable row level security;

-- Nobody who isn't signed in can touch anything.
revoke all on all tables in schema public from anon;
revoke all on all functions in schema public from anon, public;
revoke all on all tables in schema public from authenticated;

-- Profiles: members can see each other (minus anyone they've blocked);
-- you can edit only your own, and can't make yourself an admin.
grant select on public.profiles to authenticated;
grant update (name, title, city, bio, edu, jobs, avatar_url) on public.profiles to authenticated;
create policy "members see members" on public.profiles for select to authenticated
  using (public.is_member() and not public.blocked_between(auth.uid(), id));
create policy "edit own profile" on public.profiles for update to authenticated
  using (id = auth.uid()) with check (id = auth.uid());

grant select on public.investor_details to authenticated;
grant update (kind, min_check, max_check, stages, sectors, looks_for) on public.investor_details to authenticated;
create policy "members see investor details" on public.investor_details for select to authenticated
  using (public.is_member() and not public.blocked_between(auth.uid(), user_id));
create policy "edit own investor details" on public.investor_details for update to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());

-- Startups: members can see them; the team can edit; only the owner can create or delete.
grant select, insert, delete on public.startups to authenticated;
grant update (name, line, stage, raise_amount, sectors, city, traction, website) on public.startups to authenticated;
create policy "members see startups" on public.startups for select to authenticated
  using (public.is_member() and not public.blocked_with_startup(id));
create policy "founders create startups" on public.startups for insert to authenticated
  with check (owner_id = auth.uid());
create policy "team edits startup" on public.startups for update to authenticated
  using (exists (select 1 from public.startup_members sm where sm.startup_id = startups.id and sm.user_id = auth.uid()));
create policy "owner deletes startup" on public.startups for delete to authenticated
  using (owner_id = auth.uid());

grant select, insert, delete on public.startup_members to authenticated;
create policy "members see teams" on public.startup_members for select to authenticated
  using (public.is_member());
create policy "owner manages team" on public.startup_members for insert to authenticated
  with check (exists (select 1 from public.startups s where s.id = startup_id and s.owner_id = auth.uid())
              and (select role from public.profiles where id = user_id) = 'founder');
create policy "owner or self leaves team" on public.startup_members for delete to authenticated
  using (user_id = auth.uid() or exists (select 1 from public.startups s where s.id = startup_id and s.owner_id = auth.uid()));

-- Invites: you see your own codes. Creating and using them goes through join_stinge().
grant select on public.invites to authenticated;
create policy "see own invites" on public.invites for select to authenticated
  using (created_by = auth.uid() or public.is_admin());

-- Swipes: you add and see only your own.
grant select, insert on public.swipes to authenticated;
create policy "see own swipes" on public.swipes for select to authenticated using (from_user = auth.uid());
create policy "swipe as yourself" on public.swipes for insert to authenticated
  with check (from_user = auth.uid() and public.is_member());

-- Matches: visible to the people on them. Created only by the trigger.
grant select on public.matches to authenticated;
create policy "see own matches" on public.matches for select to authenticated using (public.in_match(id) or public.is_admin());

grant select, insert, delete on public.match_pins to authenticated;
create policy "own pins" on public.match_pins for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid() and public.in_match(match_id));

-- Messages: only people on the match can read or send.
grant select, insert on public.messages to authenticated;
create policy "read match messages" on public.messages for select to authenticated using (public.in_match(match_id) or public.is_admin());
create policy "send as yourself" on public.messages for insert to authenticated
  with check (sender = auth.uid() and public.in_match(match_id));

-- Coffee: people on the match can see and ask; answers go through respond_coffee().
grant select, insert on public.coffee_requests to authenticated;
create policy "see match coffee" on public.coffee_requests for select to authenticated using (public.in_match(match_id));
create policy "ask as yourself" on public.coffee_requests for insert to authenticated
  with check (requested_by = auth.uid() and public.in_match(match_id) and status = 'pending');

-- Blocks and reports.
grant select, insert, delete on public.blocks to authenticated;
create policy "own blocks" on public.blocks for all to authenticated
  using (blocker = auth.uid()) with check (blocker = auth.uid());

grant select, insert on public.reports to authenticated;
grant update (status) on public.reports to authenticated;
create policy "file reports" on public.reports for insert to authenticated with check (reporter = auth.uid());
create policy "see own reports, admins see all" on public.reports for select to authenticated
  using (reporter = auth.uid() or public.is_admin());
create policy "admins update reports" on public.reports for update to authenticated
  using (public.is_admin()) with check (public.is_admin());

-- Functions signed-in members may call.
grant execute on function
  public.join_stinge(text, public.member_role, text, boolean, boolean),
  public.likes_left(),
  public.coffee_unlocked(uuid),
  public.respond_coffee(uuid, text),
  public.unmatch(uuid),
  public.discover_investors(int),
  public.discover_startups(int),
  public.admin_reset_my_demo(),
  public.admin_make_invites(int),
  public.is_admin(), public.is_member(), public.my_role(), public.in_match(uuid),
  public.blocked_between(uuid, uuid), public.blocked_with_startup(uuid),
  public.valid_stage(text), public.valid_stages(text[]), public.valid_sectors(text[])
to authenticated;
