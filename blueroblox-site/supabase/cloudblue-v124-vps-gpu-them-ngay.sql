-- =====================================================================================================
-- CloudBlue v124 (28/12/2026) — VPS GPU: admin cộng / trừ NGÀY thuê ngay trên bảng « Đơn VPS GPU » (#94)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Cập nhật hàm public.pc_admin_rental_set(p_rental bigint, p_patch jsonb) thêm khoá patch `add_days`
--   (giữ nguyên chữ ký hàm và hành vi của `add_reinstall`, `note`):
--   - Kiểm tra hợp lệ toàn bộ đầu vào (`add_reinstall`, `add_days`) trước khi ghi dữ liệu.
--   - Đơn `waiting` (chưa giao máy): cộng / trừ trực tiếp `pc_rentals.days` (còn ít nhất 1 ngày).
--   - Đơn `active` (đang thuê): cộng / trừ hạn `pc_machines.rent_until` và `pc_rentals.until`, `days`;
--     cộng ngày khi đã quá hạn thì tính từ hiện tại; trừ ngày không được để hạn còn <= 1 giờ.
--   - Không tạo đơn hàng, không gọi buy_product / _deliver, không đụng doanh thu hay số dư.
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

create or replace function public.pc_admin_rental_set(p_rental bigint, p_patch jsonb)
 returns jsonb
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare
  r pc_rentals;
  m pc_machines;
  a int := 0;
  d int := 0;
  t_end timestamptz;
  was_off boolean := false;
begin
  -- Chỉ admin mới được phép gọi
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  if p_patch is null or jsonb_typeof(p_patch) <> 'object' then raise exception 'BAD_PATCH'; end if;

  -- Kiểm tra đầu vào `add_reinstall` (giữ nguyên hành vi bản trước)
  if p_patch ? 'add_reinstall' then
    if coalesce(p_patch->>'add_reinstall', '') !~ '^-?[0-9]{1,2}$' then raise exception 'BAD_PATCH'; end if;
    a := (p_patch->>'add_reinstall')::int;
  end if;

  -- Kiểm tra đầu vào `add_days` trước khi ghi bất cứ dữ liệu nào
  if p_patch ? 'add_days' then
    if coalesce(p_patch->>'add_days', '') !~ '^-?[0-9]{1,3}$' then raise exception 'BAD_ADD_DAYS'; end if;
    d := (p_patch->>'add_days')::int;
    if d = 0 or d < -365 or d > 365 then raise exception 'BAD_ADD_DAYS'; end if;
  end if;

  -- Khoá dòng đơn thuê để cập nhật an toàn
  select * into r from pc_rentals where id = p_rental for update;
  if r.id is null then raise exception 'NO_RENTAL'; end if;

  -- Xử lý cộng / trừ ngày thuê (không tạo đơn, không đụng doanh thu hay số dư)
  if d <> 0 then
    if r.state = 'waiting' then
      -- Đơn chưa giao máy: chỉnh số ngày thuê (tối thiểu 1 ngày); hạn sẽ tính từ lúc giao máy
      if coalesce(r.days, 0) + d < 1 then raise exception 'ADD_DAYS_FEW'; end if;
      update pc_rentals
         set days = coalesce(days, 0) + d
       where id = r.id;

    elsif r.state = 'active' then
      -- Đơn đang chạy: khoá máy gắn với đơn và kiểm tra tồn tại
      if r.pc_id is null then raise exception 'NOT_ACTIVE'; end if;
      select * into m from pc_machines where id = r.pc_id for update;
      if m.id is null then raise exception 'NOT_ACTIVE'; end if;

      was_off := m.rent_off_at is not null;

      if d > 0 then
        -- Cộng ngày: nếu đã quá hạn thì tính từ thời điểm hiện tại (giống pc_my_renew)
        t_end := greatest(coalesce(m.rent_until, r.until, now()), now()) + make_interval(days => d);
      else
        -- Trừ ngày: không cho phép hạn mới còn <= 1 giờ tính từ hiện tại
        t_end := coalesce(m.rent_until, r.until, now()) + make_interval(days => d);
        if t_end <= now() + interval '1 hour' then raise exception 'ADD_DAYS_PAST'; end if;
      end if;

      -- Cập nhật hạn trên máy và xoá các cờ cảnh báo / hết hạn / tắt máy
      update pc_machines
         set rent_until = t_end,
             rent_set_at = now(),
             rent_warned = null,
             rent_ended = null,
             rent_off_at = null,
             off_alerted = null,
             status = case when approved and status in ('ready', 'rented') then 'rented' else status end
       where id = m.id;

      -- Đồng bộ hạn và tổng số ngày trên đơn thuê
      update pc_rentals
         set until = t_end,
             days = greatest(1, coalesce(days, 0) + d)
       where id = r.id;

    else
      -- Đơn đã kết thúc hoặc đã huỷ (ended / cancelled / trạng thái khác) → từ chối
      raise exception 'NOT_ACTIVE';
    end if;
  end if;

  -- Cập nhật lượt cài lại và ghi chú như bản cũ, lấy lại bản ghi mới nhất
  update pc_rentals
     set reinstall_left = least(50, greatest(0, reinstall_left + a)),
         note = case when p_patch ? 'note' then nullif(left(btrim(coalesce(p_patch->>'note', '')), 300), '') else note end
   where id = p_rental
  returning * into r;

  return jsonb_build_object(
    'id', r.id,
    'left', r.reinstall_left,
    'note', coalesce(r.note, ''),
    'state', r.state,
    'days', r.days,
    'add_days', d,
    'until', coalesce(t_end, r.until),
    'was_off', was_off
  );
end
$function$;

revoke all on function public.pc_admin_rental_set(bigint, jsonb) from public, anon;
grant execute on function public.pc_admin_rental_set(bigint, jsonb) to authenticated;

commit;

notify pgrst, 'reload schema';
