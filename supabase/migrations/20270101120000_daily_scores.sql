-- Denní bitva: žebříček (2027-01). Projekt ryfhbzotchnirkbtslzf.
-- Každý den jedna bitva určená datem (Europe/Prague). Do žebříčku jde jen vítězství, řadí se podle času (s), pak ztrát.
-- Klient nezapisuje do tabulky přímo: jen přes daily_submit (meze, nick ze serveru, ponechá nejlepší pokus dne).
create table if not exists public.daily_scores (
  day date not null,
  user_id uuid not null references auth.users(id) on delete cascade,
  nick text not null check (char_length(nick) between 1 and 24),
  time_s integer not null check (time_s between 60 and 7200),
  losses integer not null check (losses between 0 and 100000),
  kills integer not null check (kills between 0 and 100000),
  hash text check (char_length(hash) <= 32),
  tries integer not null default 1,
  updated_at timestamptz not null default now(),
  primary key (day, user_id)
);
create index if not exists daily_scores_rank on public.daily_scores (day, time_s, losses);
alter table public.daily_scores enable row level security;
revoke all on public.daily_scores from anon, authenticated;
grant select (day, nick, time_s, losses, kills, user_id) on public.daily_scores to anon, authenticated;
drop policy if exists "daily read all" on public.daily_scores;
create policy "daily read all" on public.daily_scores for select to anon, authenticated using (true);
-- moderátor (autor hry) smí smazat podezřelý výsledek; nikdo jiný z klientů nemaže
grant delete on public.daily_scores to authenticated;
drop policy if exists "daily delete mod" on public.daily_scores;
create policy "daily delete mod" on public.daily_scores for delete to authenticated using ((select public.is_moderator()));

create or replace function public.daily_submit(p_day date, p_time integer, p_losses integer, p_kills integer, p_hash text)
returns integer language plpgsql security definer set search_path = '' as $$
declare uid uuid := (select auth.uid()); n text; today date := (now() at time zone 'Europe/Prague')::date; r integer;
begin
  if uid is null then raise exception 'not_authenticated'; end if;
  if p_day is null or p_day < today - 1 or p_day > today then raise exception 'daily_bad_day'; end if;
  if p_time is null or p_time < 60 or p_time > 7200 then raise exception 'daily_bad_time'; end if;
  if p_losses is null or p_losses < 0 or p_losses > 100000 or p_kills is null or p_kills < 0 or p_kills > 100000 then raise exception 'daily_bad_stats'; end if;
  -- bitva trvá aspoň 60 s, takže dva zápisy do minuty nejsou poctivé
  if exists (select 1 from public.daily_scores d where d.user_id = uid and d.day = p_day and d.updated_at > now() - interval '60 seconds') then
    raise exception 'rate_limit';
  end if;
  select left(btrim(coalesce(u.raw_user_meta_data->>'nick', '')), 24) into n from auth.users u where u.id = uid;
  if n is null or n = '' then n := 'Hráč'; end if;
  if not exists (select 1 from public.moderators m where m.user_id = uid)
     and lower(n) ~ '(rakuš|rakus|autor|admin|moderát|moderat|správce|spravce|airepublic)' then n := 'Hráč'; end if;
  insert into public.daily_scores as d (day, user_id, nick, time_s, losses, kills, hash)
    values (p_day, uid, n, p_time, p_losses, p_kills, left(p_hash, 32))
  on conflict (day, user_id) do update set
    nick = excluded.nick,
    tries = d.tries + 1,
    updated_at = now(),
    time_s = case when (excluded.time_s, excluded.losses) < (d.time_s, d.losses) then excluded.time_s else d.time_s end,
    kills  = case when (excluded.time_s, excluded.losses) < (d.time_s, d.losses) then excluded.kills  else d.kills  end,
    hash   = case when (excluded.time_s, excluded.losses) < (d.time_s, d.losses) then excluded.hash   else d.hash   end,
    losses = case when (excluded.time_s, excluded.losses) < (d.time_s, d.losses) then excluded.losses else d.losses end;
  select 1 + count(*) into r from public.daily_scores o, public.daily_scores me
    where me.day = p_day and me.user_id = uid and o.day = p_day and (o.time_s, o.losses) < (me.time_s, me.losses);
  return r;
end $$;
revoke execute on function public.daily_submit(date, integer, integer, integer, text) from public, anon;
grant execute on function public.daily_submit(date, integer, integer, integer, text) to authenticated;

-- pořadí přihlášeného hráče v daném dni (null = ještě nic nezapsal)
create or replace function public.daily_rank(p_day date) returns integer language sql stable security definer set search_path = '' as $$
  select 1 + (select count(*) from public.daily_scores o where o.day = p_day and (o.time_s, o.losses) < (me.time_s, me.losses))::integer
  from public.daily_scores me where me.day = p_day and me.user_id = (select auth.uid());
$$;
revoke execute on function public.daily_rank(date) from public, anon;
grant execute on function public.daily_rank(date) to authenticated;
