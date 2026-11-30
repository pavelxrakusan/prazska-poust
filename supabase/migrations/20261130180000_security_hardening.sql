-- Bezpečnostní zpevnění (revize 2026-11-30). Projekt ryfhbzotchnirkbtslzf. Aplikováno 2026-11-30 přes Supabase MCP.

-- progress: rozumná velikost a tvar uloženého postupu
alter table public.progress
  add constraint progress_data_object check (jsonb_typeof(data) = 'object') not valid,
  add constraint progress_data_size check (pg_column_size(data) <= 50000) not valid;
alter table public.progress validate constraint progress_data_object;
alter table public.progress validate constraint progress_data_size;

-- messages: čas vložení vždy ze serveru (jinak šel limit obejít podvrženým created_at),
-- odpovědi jen na hlavní vzkazy a globální limit proti spamu z mnoha účtů
create or replace function public.messages_rate_limit() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  new.created_at := now();
  if (select count(*) from public.messages m where m.user_id = new.user_id and m.created_at > now() - interval '10 minutes') >= 5 then
    raise exception 'rate_limit';
  end if;
  if (select count(*) from public.messages m where m.created_at > now() - interval '1 hour') >= 120 then
    raise exception 'rate_limit_global';
  end if;
  if new.reply_to is not null and exists (select 1 from public.messages p where p.id = new.reply_to and p.reply_to is not null) then
    raise exception 'reply_to_reply';
  end if;
  return new;
end $$;
revoke execute on function public.messages_rate_limit() from public, anon, authenticated;

-- index pro limit vzkazů na uživatele (count podle user_id + created_at)
create index if not exists messages_user_created_idx on public.messages (user_id, created_at desc);

-- nejmenší nutná práva (výchozí granty Supabase dávaly anon/authenticated vše včetně TRUNCATE, na který RLS neplatí)
revoke all on public.progress, public.messages from anon, authenticated;
grant select, insert, update, delete on public.progress to authenticated;
grant select on public.messages to anon, authenticated;
grant insert (nick, kind, body, reply_to), delete on public.messages to authenticated;
