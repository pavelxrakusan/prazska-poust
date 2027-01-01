-- Týdenní výzva: žebříček (2027-01). Projekt ryfhbzotchnirkbtslzf.
-- Každý ISO týden (pondělí = ws, Europe/Prague) jedna bitva se zvláštním pravidlem. Řadí se podle času vítězství (s), pak ztrát.
-- Klient nezapisuje do tabulky přímo: jen přes weekly_submit (meze, nick ze serveru, ponechá nejlepší pokus týdne).
create table if not exists public.weekly_scores (
  ws date not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  nick text not null check (char_length(nick) between 1 and 24),
  time_s integer not null check (time_s between 60 and 7200),
  losses integer not null check (losses between 0 and 100000),
  kills integer not null check (kills between 0 and 100000),
  hash text check (char_length(hash) <= 32),
  tries integer not null default 1,
  updated_at timestamptz not null default now(),
  primary key (ws, user_id)
);
create index if not exists weekly_scores_rank on public.weekly_scores (ws, time_s, losses);
alter table public.weekly_scores enable row level security;
revoke all on public.weekly_scores from anon, authenticated;
grant select (ws, nick, time_s, losses, kills, user_id) on public.weekly_scores to anon, authenticated;
drop policy if exists "weekly read all" on public.weekly_scores;
create policy "weekly read all" on public.weekly_scores for select to anon, authenticated using (true);
grant delete on public.weekly_scores to authenticated;
drop policy if exists "weekly delete mod" on public.weekly_scores;
create policy "weekly delete mod" on public.weekly_scores for delete to authenticated using ((select public.is_moderator()));

create or replace function public.weekly_submit(p_ws date, p_time integer, p_losses integer, p_kills integer, p_hash text)
returns integer language plpgsql security definer set search_path = '' as $$
declare uid uuid := (select auth.uid()); n text; today date := (now() at time zone 'Europe/Prague')::date;
  mon date := today - (extract(isodow from today)::integer - 1); r integer;
begin
  if uid is null then raise exception 'not_authenticated'; end if;
  -- tento týden, nebo minulý (dohrání bitvy přes půlnoc z neděle na pondělí)
  if p_ws is null or (p_ws <> mon and p_ws <> mon - 7) then raise exception 'weekly_bad_week'; end if;
  if p_ws = mon - 7 and today <> mon then raise exception 'weekly_bad_week'; end if;
  if p_time is null or p_time < 60 or p_time > 7200 then raise exception 'weekly_bad_time'; end if;
  if p_losses is null or p_losses < 0 or p_losses > 100000 or p_kills is null or p_kills < 0 or p_kills > 100000 then raise exception 'weekly_bad_stats'; end if;
  if exists (select 1 from public.weekly_scores w where w.user_id = uid and w.ws = p_ws and w.updated_at > now() - interval '60 seconds') then
    raise exception 'rate_limit';
  end if;
  select left(btrim(coalesce(u.raw_user_meta_data->>'nick', '')), 24) into n from auth.users u where u.id = uid;
  if n is null or n = '' then n := 'Hráč'; end if;
  if not exists (select 1 from public.moderators m where m.user_id = uid)
     and lower(n) ~ '(rakuš|rakus|autor|admin|moderát|moderat|správce|spravce|airepublic)' then n := 'Hráč'; end if;
  insert into public.weekly_scores as w (ws, user_id, nick, time_s, losses, kills, hash)
    values (p_ws, uid, n, p_time, p_losses, p_kills, left(p_hash, 32))
  on conflict (ws, user_id) do update set
    nick = excluded.nick,
    tries = w.tries + 1,
    updated_at = now(),
    time_s = case when (excluded.time_s, excluded.losses) < (w.time_s, w.losses) then excluded.time_s else w.time_s end,
    kills  = case when (excluded.time_s, excluded.losses) < (w.time_s, w.losses) then excluded.kills  else w.kills  end,
    hash   = case when (excluded.time_s, excluded.losses) < (w.time_s, w.losses) then excluded.hash   else w.hash   end,
    losses = case when (excluded.time_s, excluded.losses) < (w.time_s, w.losses) then excluded.losses else w.losses end;
  select 1 + count(*) into r from public.weekly_scores o, public.weekly_scores me
    where me.ws = p_ws and me.user_id = uid and o.ws = p_ws and (o.time_s, o.losses) < (me.time_s, me.losses);
  return r;
end $$;
revoke execute on function public.weekly_submit(date, integer, integer, integer, text) from public, anon;
grant execute on function public.weekly_submit(date, integer, integer, integer, text) to authenticated;

create or replace function public.weekly_rank(p_ws date) returns integer language sql stable security definer set search_path = '' as $$
  select 1 + (select count(*) from public.weekly_scores o where o.ws = p_ws and (o.time_s, o.losses) < (me.time_s, me.losses))::integer
  from public.weekly_scores me where me.ws = p_ws and me.user_id = (select auth.uid());
$$;
revoke execute on function public.weekly_rank(date) from public, anon;
grant execute on function public.weekly_rank(date) to authenticated;
