-- DrugLens AI saved-work schema (Supabase Postgres).
--
-- Run this once in the Supabase SQL editor, in a project you created.
-- Every row is owned by the signed-in user's subject claim ("sub") from the
-- identity provider (Auth0). Row-level security is ON, so the database itself
-- decides what a request may read or write. The app also filters by the same
-- claim, so a mistake in the app cannot show another user's row.
--
-- There is no service key in this app: all calls use the user's own access
-- token. If a request has no valid token, every policy below fails and the
-- request sees nothing.
--
-- Prerequisite (Supabase dashboard, Authentication > Third-party auth):
--   add Auth0 as a third-party provider with your Auth0 issuer URL, and give
--   the Auth0 access token a "role" claim of "authenticated".

-- ---------------------------------------------------------------------------
-- 1. Saved work: one row per saved item, with a kind so the page can group it.
--    kind = 'molecule' | 'comparison' | 'batch' | 'lab'
--    payload holds only the small inputs: SMILES, typed labels, batch rows
--    (capped at 200 by the app) and Lab Tools inputs. Results are re-computed
--    on load, never replayed, so a saved item can never show a stale number.
-- ---------------------------------------------------------------------------
create table if not exists public.saved_work (
  id           uuid primary key default gen_random_uuid(),
  user_id      text        not null,
  kind         text        not null default 'molecule'
               check (kind in ('molecule', 'comparison', 'batch', 'lab')),
  title        text        not null default 'Untitled work',
  fingerprint  text        not null,
  payload      jsonb       not null default '{}'::jsonb,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  constraint saved_work_one_per_user_fingerprint unique (user_id, fingerprint),
  constraint saved_work_title_length check (char_length(title) <= 120),
  constraint saved_work_payload_size  check (pg_column_size(payload) <= 262144)
);

create index if not exists saved_work_user_updated_idx
  on public.saved_work (user_id, updated_at desc);

-- ---------------------------------------------------------------------------
-- 2. Settings: theme, presentation mode and last page. One row per user.
-- ---------------------------------------------------------------------------
create table if not exists public.saved_settings (
  user_id      text primary key,
  theme        text not null default 'light' check (theme in ('light', 'dark')),
  presentation boolean not null default false,
  last_page    text not null default 'Home',
  updated_at   timestamptz not null default now()
);

-- ---------------------------------------------------------------------------
-- 3. Row-level security: a user can only touch rows whose user_id equals the
--    "sub" claim in their own token.
-- ---------------------------------------------------------------------------
alter table public.saved_work     enable row level security;
alter table public.saved_settings enable row level security;

drop policy if exists "own saved work" on public.saved_work;
create policy "own saved work" on public.saved_work
  for all
  using (user_id = auth.jwt() ->> 'sub')
  with check (user_id = auth.jwt() ->> 'sub');

drop policy if exists "own settings" on public.saved_settings;
create policy "own settings" on public.saved_settings
  for all
  using (user_id = auth.jwt() ->> 'sub')
  with check (user_id = auth.jwt() ->> 'sub');

-- Guests (no token, or the anon role) get nothing at all.
revoke all on public.saved_work     from anon;
revoke all on public.saved_settings from anon;
grant select, insert, update, delete on public.saved_work     to authenticated;
grant select, insert, update, delete on public.saved_settings to authenticated;

-- ---------------------------------------------------------------------------
-- 4. updated_at maintenance
-- ---------------------------------------------------------------------------
create or replace function public.touch_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists saved_work_touch on public.saved_work;
create trigger saved_work_touch
  before update on public.saved_work
  for each row execute function public.touch_updated_at();

drop trigger if exists saved_settings_touch on public.saved_settings;
create trigger saved_settings_touch
  before update on public.saved_settings
  for each row execute function public.touch_updated_at();

-- ---------------------------------------------------------------------------
-- 5. "Delete all my data": a security-definer function that removes only the
--    caller's rows. It cannot delete anyone else's, because the user id comes
--    from the caller's token, never from an argument.
-- ---------------------------------------------------------------------------
create or replace function public.delete_my_data()
returns void
language sql
security definer
set search_path = public
as $$
  delete from public.saved_work     where user_id = auth.jwt() ->> 'sub';
  delete from public.saved_settings where user_id = auth.jwt() ->> 'sub';
$$;

revoke all on function public.delete_my_data() from anon;
grant execute on function public.delete_my_data() to authenticated;

-- ---------------------------------------------------------------------------
-- 6. Verification queries for you (run after the app has saved something).
--    The first must return your row count; the second must return 0 for any
--    other user's id.
-- ---------------------------------------------------------------------------
-- select count(*) from public.saved_work where user_id = auth.jwt() ->> 'sub';
-- select count(*) from public.saved_work where user_id <> auth.jwt() ->> 'sub';
