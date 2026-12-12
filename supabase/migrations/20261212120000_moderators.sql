-- Moderace vzkazů (release 2026-12-12). Projekt ryfhbzotchnirkbtslzf.
-- Moderátor (autor hry) smí mazat cizí vzkazy a smí psát pod vyhrazeným jménem; jeho vzkazy nesou značku mod.
-- Seznam moderátorů mění jen správce databáze (klient do tabulky nevidí ani nepíše).
create table if not exists public.moderators (
  user_id uuid primary key references auth.users(id) on delete cascade,
  created_at timestamptz not null default now()
);
alter table public.moderators enable row level security;
revoke all on public.moderators from anon, authenticated;
grant select on public.moderators to authenticated;
-- každý vidí jen svůj řádek (zjistí, zda je moderátor); zápis nemá nikdo z klientů
create policy "moderators read own" on public.moderators for select to authenticated using ((select auth.uid()) = user_id);

create or replace function public.is_moderator() returns boolean language sql stable security invoker set search_path = '' as $$
  select exists (select 1 from public.moderators m where m.user_id = (select auth.uid()));
$$;
revoke execute on function public.is_moderator() from public, anon;
grant execute on function public.is_moderator() to authenticated;

alter table public.messages add column if not exists mod boolean not null default false;

-- mazání: vlastní vzkaz, nebo cokoli pro moderátora
drop policy if exists "messages delete own" on public.messages;
drop policy if exists "messages_delete_own_or_mod" on public.messages;
create policy "messages_delete_own_or_mod" on public.messages for delete to authenticated
  using ((select auth.uid()) = user_id or (select public.is_moderator()));

-- trigger: moderátor smí vyhrazené jméno, značku mod určuje jen server
create or replace function public.messages_rate_limit() returns trigger language plpgsql security definer set search_path = '' as $$
declare n text; ismod boolean;
begin
  new.created_at := now();
  ismod := exists (select 1 from public.moderators m where m.user_id = new.user_id);
  new.mod := ismod;
  select left(btrim(coalesce(u.raw_user_meta_data->>'nick', '')), 24) into n from auth.users u where u.id = new.user_id;
  if n is null or n = '' then n := 'Hráč'; end if;
  if not ismod and lower(n) ~ '(rakuš|rakus|autor|admin|moderát|moderat|správce|spravce|airepublic)' then
    raise exception 'nick_reserved';
  end if;
  new.nick := n;
  if (select count(*) from public.messages m where m.user_id = new.user_id and m.created_at > now() - interval '10 minutes') >= 5 then
    raise exception 'rate_limit';
  end if;
  if (select count(*) from public.messages m where m.created_at > now() - interval '1 hour') >= 400 then
    raise exception 'rate_limit_global';
  end if;
  if new.reply_to is not null and exists (select 1 from public.messages p where p.id = new.reply_to and p.reply_to is not null) then
    raise exception 'reply_to_reply';
  end if;
  return new;
end $$;
revoke execute on function public.messages_rate_limit() from public, anon, authenticated;
