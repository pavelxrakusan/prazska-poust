-- Vzkazy hráčů (jednoduché fórum). Už aplikováno v projektu ryfhbzotchnirkbtslzf.
create table public.messages (
  id bigint generated always as identity primary key,
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  nick text not null check (char_length(nick) between 1 and 24),
  kind text not null default 'jine' check (kind in ('pripominka','chyba','napad','jine')),
  body text not null check (char_length(body) between 2 and 1500),
  reply_to bigint references public.messages(id) on delete cascade,
  created_at timestamptz not null default now()
);
create index messages_created_idx on public.messages (created_at desc);
create index messages_reply_idx on public.messages (reply_to);
alter table public.messages enable row level security;
create policy "messages readable by all" on public.messages for select to anon, authenticated using (true);
create policy "messages insert own" on public.messages for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "messages delete own" on public.messages for delete to authenticated using ((select auth.uid()) = user_id);
grant select on public.messages to anon, authenticated;
grant insert, delete on public.messages to authenticated;
create or replace function public.messages_rate_limit() returns trigger language plpgsql security definer set search_path = '' as $$
begin
  if (select count(*) from public.messages m where m.user_id = new.user_id and m.created_at > now() - interval '10 minutes') >= 5 then
    raise exception 'rate_limit';
  end if;
  return new;
end $$;
revoke execute on function public.messages_rate_limit() from public, anon, authenticated;
create trigger messages_rate_limit before insert on public.messages for each row execute function public.messages_rate_limit();
