-- =====================================================================================================
-- CloudBlue v121 (25/12/2026) — XẾP ĐƠN ĐỔI ANDROID VÀO MÁY CHỦ ÍT NGƯỜI NHẤT (BỔ SUNG v119)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Đơn đổi Android được tạo với node = 'wait-old' (chờ máy cũ xoá xong). Khi máy cũ xoá xong,
--   dịch vụ PATCH node → null; trigger v119 (zz_cp_place, BEFORE INSERT) không chạy cho UPDATE nên
--   bỏ sót đơn này.
--   - Chỉ THÊM 1 hàm mới (public._cp_place_upd) và 1 trigger BEFORE UPDATE OF node (zz_cp_place_upd)
--     với điều kiện WHEN (old.node = 'wait-old' and new.node is null).
--   - Dùng lại nguyên vẹn public._cp_place_pick(...) của v119.
--   - KHÔNG sửa / drop _cp_place_pick, _cp_place_ins, zz_cp_place hay bất kỳ hàm đang chạy nào.
--   - Nếu không tìm được máy chủ phù hợp hoặc có lỗi bất ngờ → giữ node = null để máy chủ tự giành đơn.
--
-- CÔNG TẮC TẮT KHẨN CẤP (dùng chung công tắc cp_place_off của v119):
--   update public.settings set data = coalesce(data, '{}'::jsonb) || '{"cp_place_off": true}'::jsonb where id = 1;
--   (Bật lại: update public.settings set data = coalesce(data, '{}'::jsonb) - 'cp_place_off' where id = 1;)
--
-- Gỡ trigger nếu cần (về lại v119, KHÔNG đụng _cp_place_pick / _cp_place_ins / zz_cp_place):
--   drop trigger if exists zz_cp_place_upd on public.cloud_phones;
--   update public.settings set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('cp_place_v', 119) where id = 1;
--
-- Kiểm sau khi chạy:
--   select data->'cp_place_v' v, data->'cp_place_off' off from public.settings where id = 1; -- v = 121
--   select tgrelid::regclass tbl, tgname from pg_trigger
--    where tgrelid = 'public.cloud_phones'::regclass and tgname = 'zz_cp_place_upd' and not tgisinternal;
--   Bài kiểm đầy đủ (tự hoàn tác): cloudblue-v121-kiem-thu.sql
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

-- ---------- 1. Hàm trigger BEFORE UPDATE OF node cho đơn đổi Android (wait-old → null) ----------
create or replace function public._cp_place_upd()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
-- v121: tự gán new.node cho đơn đổi Android khi node chuyển từ 'wait-old' sang null; mọi lỗi đều bỏ qua
declare
  v_off text;
begin
  if new.status = 'pending' and new.real_device is null then
    select lower(trim(coalesce(s.data->>'cp_place_off', '')))
      into v_off
      from public.settings s
     where s.id = 1;
    if coalesce(v_off, '') in ('true', '1') then
      return new;
    end if;
    new.node := public._cp_place_pick(new.android, new.ram, new.cpu, new.avoid_node, new.id);
  end if;
  return new;
exception when others then
  return new;
end
$function$;
revoke all on function public._cp_place_upd() from public, anon, authenticated;

-- ---------- 2. Trigger zz_cp_place_upd: chỉ chạy khi old.node = 'wait-old' và new.node is null ----------
drop trigger if exists zz_cp_place_upd on public.cloud_phones;
create trigger zz_cp_place_upd
  before update of node on public.cloud_phones
  for each row
  when (old.node = 'wait-old' and new.node is null)
  execute function public._cp_place_upd();

-- ---------- 3. Dấu phiên bản ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('cp_place_v', 121)
 where id = 1;

commit;
notify pgrst, 'reload schema';
