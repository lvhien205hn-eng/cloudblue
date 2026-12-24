-- =====================================================================================================
-- CloudBlue v112 (24/12/2026) — 📊 THEO DÕI TIẾN ĐỘ LÊN CH PLAY
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Lưu 1 bản ghi JSON trạng thái tiến độ xuất bản app lên CH Play (do chương trình theo dõi nội bộ đọc
--   Play Console rồi ghi bằng service_role) và cung cấp 1 RPC riêng cho admin xem trên trang chplay.html.
--
-- Nguyên tắc tách biệt:
--   CHỈ THÊM MỚI — không sửa bảng / hàm đang chạy, không tạo trigger, không đụng bảng settings.
--
-- Thành phần:
--   1. Bảng public.play_track(id, data, updated_at) — chỉ có duy nhất 1 dòng id = 1 (check (id = 1));
--      bật RLS không policy, thu hồi toàn bộ quyền của public / anon / authenticated, chỉ cấp
--      select / insert / update cho service_role.
--   2. Khởi tạo sẵn dòng id = 1 (idempotent).
--   3. RPC public.admin_play_track() — security definer, chỉ admin (public.is_admin()), trả
--      {v: 112, data, updated_at}; thu hồi quyền public / anon, chỉ cấp execute cho authenticated.
--
-- Chạy lại nhiều lần an toàn (idempotent).
--
-- Kiểm sau khi chạy:
--   select id, jsonb_typeof(data) t, updated_at from public.play_track;
--   select proname, prosecdef from pg_proc where proname = 'admin_play_track';
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v112-kiem-thu.sql)
--
-- Gỡ (nếu cần):
--   drop function if exists public.admin_play_track();
--   drop table if exists public.play_track;
-- =====================================================================================================

begin;

-- ---------- 1. Bảng lưu trạng thái tiến độ CH Play (duy nhất 1 dòng id = 1) ----------
create table if not exists public.play_track (
  id int primary key default 1 check (id = 1),
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);

alter table public.play_track enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_track from public, anon, authenticated;
grant select, insert, update on table public.play_track to service_role;

-- ---------- 2. Khởi tạo dòng mặc định id = 1 ----------
insert into public.play_track(id) values (1) on conflict (id) do nothing;

-- ---------- 3. RPC admin đọc tiến độ CH Play ----------
create or replace function public.admin_play_track()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  v_data jsonb;
  v_updated_at timestamptz;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  select t.data, t.updated_at
    into v_data, v_updated_at
    from public.play_track t
   where t.id = 1;

  return jsonb_build_object(
    'v', 112,
    'data', coalesce(v_data, '{}'::jsonb),
    'updated_at', v_updated_at
  );
end $function$;

revoke all on function public.admin_play_track() from public;
revoke all on function public.admin_play_track() from anon;
grant execute on function public.admin_play_track() to authenticated;

commit;
notify pgrst, 'reload schema';
