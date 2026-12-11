-- Vzkazy: přezdívku určuje server, ne klient (audit 2026-12-11). Projekt ryfhbzotchnirkbtslzf.
-- Klient dál posílá nick (kvůli kompatibilitě), ale trigger ho přepíše přezdívkou z účtu
-- (user_metadata.nick), jinak 'Hráč'. Nikdy z e-mailu. Rezervovaná jména jsou zakázaná.
-- Globální limit zvýšen ze 120 na 400 za hodinu (4 účty ho dřív zahltily), hlavní ochrana je limit na uživatele.
create or replace function public.messages_rate_limit() returns trigger language plpgsql security definer set search_path = '' as $$
declare n text;
begin
  new.created_at := now();
  select left(btrim(coalesce(u.raw_user_meta_data->>'nick', '')), 24) into n from auth.users u where u.id = new.user_id;
  if n is null or n = '' then n := 'Hráč'; end if;
  if lower(n) ~ '(rakuš|rakus|autor|admin|moderát|moderat|správce|spravce|airepublic)' then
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
