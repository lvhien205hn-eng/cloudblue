-- =====================================================================================================
-- CloudBlue v120 (25/12/2026) — ⛔ CẤM NGƯỜI THỬ CH PLAY (#67)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Cho phép shop cấm vĩnh viễn 1 tài khoản khỏi chương trình thử nghiệm CH Play (không thể gửi lại
--   Gmail ở cloudblue.vn/#thu-chplay và không thể nhận máy quà dùng thử trên app CH Play).
--   - Thêm bảng public.play_tester_bans(user_id uuid primary key, note text not null default '',
--     at timestamptz not null default now()), bật RLS không policy, thu hồi toàn bộ quyền của
--     public / anon / authenticated (chỉ service_role thao tác qua Bảng CH Play).
--   - Thêm hàm public._play_tester_ban_guard() + trigger BEFORE INSERT OR UPDATE zz_play_tester_ban
--     trên public.play_testers: nếu user nằm trong play_tester_bans và new.status is distinct from
--     'removed' → chặn với mã lỗi 'PT_BANNED'.
--   - Thêm hàm public._play_trial_ban_guard() + trigger BEFORE INSERT zz_play_trial_ban trên
--     public.play_trials: nếu user nằm trong play_tester_bans → chặn với mã lỗi 'TRIAL_USED'.
--   - Ghi dấu phiên bản settings.data.play_ban_v = 120.
--
-- Nguyên tắc tách biệt:
--   CHỈ THÊM MỚI — không sửa bảng / hàm đang chạy.
--
-- Kiểm sau khi chạy:
--   select data->'play_ban_v' v from public.settings where id = 1; -- v = 120
--   select tgrelid::regclass tbl, tgname from pg_trigger
--    where tgname in ('zz_play_tester_ban', 'zz_play_trial_ban') and not tgisinternal;
--   select relname, relrowsecurity from pg_class where relname = 'play_tester_bans';
--   Bài kiểm đầy đủ (tự hoàn tác): cloudblue-v120-kiem-thu.sql
--
-- Gỡ hẳn (nếu cần):
--   drop trigger if exists zz_play_tester_ban on public.play_testers;
--   drop trigger if exists zz_play_trial_ban on public.play_trials;
--   drop function if exists public._play_tester_ban_guard();
--   drop function if exists public._play_trial_ban_guard();
--   drop table if exists public.play_tester_bans;
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'play_ban_v' where id = 1;
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

-- ---------- 1. Bảng danh sách tài khoản bị cấm thử CH Play ----------
create table if not exists public.play_tester_bans (
  user_id uuid primary key,
  note text not null default '',
  at timestamptz not null default now()
);
alter table public.play_tester_bans enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_tester_bans from public, anon, authenticated;
grant all on table public.play_tester_bans to service_role;

-- ---------- 2. Hàm + trigger BEFORE INSERT OR UPDATE trên play_testers ----------
create or replace function public._play_tester_ban_guard()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
begin
  -- v120: chặn tài khoản đã bị shop cấm đăng ký lại / chuyển sang trạng thái khác 'removed'
  if new.status is distinct from 'removed'
     and exists (select 1 from public.play_tester_bans b where b.user_id = new.user_id) then
    raise exception using errcode = 'P0001', message = 'PT_BANNED';
  end if;
  return new;
end
$function$;
revoke all on function public._play_tester_ban_guard() from public, anon, authenticated;

drop trigger if exists zz_play_tester_ban on public.play_testers;
create trigger zz_play_tester_ban
  before insert or update on public.play_testers
  for each row execute function public._play_tester_ban_guard();

-- ---------- 3. Hàm + trigger BEFORE INSERT trên play_trials ----------
create or replace function public._play_trial_ban_guard()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
begin
  -- v120: chặn tài khoản đã bị shop cấm nhận máy quà dùng thử CH Play
  if exists (select 1 from public.play_tester_bans b where b.user_id = new.user_id) then
    raise exception using errcode = 'P0001', message = 'TRIAL_USED';
  end if;
  return new;
end
$function$;
revoke all on function public._play_trial_ban_guard() from public, anon, authenticated;

drop trigger if exists zz_play_trial_ban on public.play_trials;
create trigger zz_play_trial_ban
  before insert on public.play_trials
  for each row execute function public._play_trial_ban_guard();

-- ---------- 4. Dấu phiên bản ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('play_ban_v', 120)
 where id = 1;

commit;
notify pgrst, 'reload schema';
