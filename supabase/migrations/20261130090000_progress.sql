-- Postup kampaně hráče (1 řádek na uživatele). Už aplikováno v projektu ryfhbzotchnirkbtslzf.
create table public.progress (
  user_id uuid primary key references auth.users(id) on delete cascade,
  nick text check (char_length(nick) <= 24),
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.progress enable row level security;
create policy "own progress select" on public.progress for select to authenticated using ((select auth.uid()) = user_id);
create policy "own progress insert" on public.progress for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "own progress update" on public.progress for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "own progress delete" on public.progress for delete to authenticated using ((select auth.uid()) = user_id);
grant select, insert, update, delete on public.progress to authenticated;
revoke all on public.progress from anon;
