-- =====================================================================================================
-- CloudBlue v121 — BÀI KIỂM (chạy trên prod, KHÔNG để lại gì)
-- -----------------------------------------------------------------------------------------------------
-- Cần chạy SAU cloudblue-v121-xep-may-chu-doi-android.sql (hoặc nối sau thân file đó, bỏ « commit; »).
-- Cả khối kết thúc bằng raise exception 'KETQUA …' → mọi dòng thêm / sửa thử (settings, cloud_phones)
-- tự hoàn tác hoàn toàn; kết quả nằm trong thông báo lỗi.
-- KHÔNG đụng tài khoản admin.
-- Đạt khi trigger_co = true, v = 121 và mọi ca là "dung" (hoặc "bo_qua" khi thiếu dữ liệu thử),
-- không có "SAI".
-- =====================================================================================================

do $$
declare
  v_old_settings jsonb;
  v_uid          uuid;
  v_rdev         public.cloud_phones.real_device%type;
  v_id           uuid;
  v_id2          uuid;
  v_pick         text;
  v_node         text;
  v_node2        text;
  v_err          text;
  r              jsonb := '{}'::jsonb;
begin
  -- 0. Trạng thái trigger & dấu phiên bản
  r := r || jsonb_build_object(
    'trigger_co', exists (
      select 1 from pg_trigger
       where tgrelid = 'public.cloud_phones'::regclass
         and tgname = 'zz_cp_place_upd'
         and not tgisinternal
    ),
    'v', (select data->'cp_place_v' from public.settings where id = 1)
  );

  -- Chọn 1 user thường (KHÔNG đụng tài khoản admin) + lưu settings gốc
  select p.id into v_uid
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
   order by p.id
   limit 1;
  select data into v_old_settings from public.settings where id = 1;

  -- Chọn 1 real_device để thử ca b (ưu tiên máy đang rảnh)
  select d.id into v_rdev
    from public.real_devices d
   where not exists (
     select 1 from public.cloud_phones p
      where p.real_device = d.id
        and p.status in ('pending', 'creating', 'active')
   )
   order by d.id
   limit 1;
  if v_rdev is null then
    select d.id into v_rdev
      from public.real_devices d
     order by d.id
     limit 1;
  end if;

  -- a) a_doi_android: wait-old → null, pending, máy ảo → được gán node đúng bằng _cp_place_pick
  update public.settings
     set data = coalesce(data, '{}'::jsonb) - 'cp_place_off'
   where id = 1;

  if v_uid is null then
    r := r || '{"a_doi_android":"bo_qua"}'::jsonb;
  else
    v_pick := null;
    v_node := null;
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v121 doi android', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, 'wait-old')
      returning id into v_id;

      v_pick := public._cp_place_pick('12', 3, 3, null, v_id);

      update public.cloud_phones
         set node = null
       where id = v_id
      returning node into v_node;

      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    if v_err is not null then
      r := r || jsonb_build_object('a_doi_android', 'SAI: ' || v_err);
    elsif v_pick is null then
      r := r || '{"a_doi_android":"bo_qua"}'::jsonb;
    elsif v_node is not null and v_node = v_pick then
      r := r || '{"a_doi_android":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object(
        'a_doi_android', 'SAI: node=' || coalesce(v_node, 'null') || ' want=' || v_pick
      );
    end if;
  end if;

  -- b) b_may_that: real_device khác null → giữ null
  if v_uid is null or v_rdev is null then
    r := r || '{"b_may_that":"bo_qua"}'::jsonb;
  else
    v_node := 'sentinel';
    v_err := null;
    begin
      -- real_guard chặn thêm đơn máy thật ngoài BlueReal (REAL_ONLY_ORDER) → mở khoá cục bộ trong khối này (tự hoàn tác cùng UNDO_CASE)
      perform set_config('cb.real_ok', '1', true);
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node, real_device)
      values (v_uid, 'Kiem thu v121 may that', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, 'wait-old', v_rdev)
      returning id into v_id;

      update public.cloud_phones
         set node = null
       where id = v_id
      returning node into v_node;

      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    if v_err is not null then
      r := r || jsonb_build_object('b_may_that', 'SAI: ' || v_err);
    elsif v_node is null then
      r := r || '{"b_may_that":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object('b_may_that', 'SAI: node=' || v_node);
    end if;
  end if;

  -- c) c_tat: cp_place_off = true → giữ null
  if v_uid is null then
    r := r || '{"c_tat":"bo_qua"}'::jsonb;
  else
    update public.settings
       set data = coalesce(data, '{}'::jsonb) || '{"cp_place_off": true}'::jsonb
     where id = 1;

    v_node := 'sentinel';
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v121 tat', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, 'wait-old')
      returning id into v_id;

      update public.cloud_phones
         set node = null
       where id = v_id
      returning node into v_node;

      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    update public.settings
       set data = v_old_settings
     where id = 1;

    if v_err is not null then
      r := r || jsonb_build_object('c_tat', 'SAI: ' || v_err);
    elsif v_node is null then
      r := r || '{"c_tat":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object('c_tat', 'SAI: node=' || v_node);
    end if;
  end if;

  -- d) d_node_khac: cập nhật node khác (null → 'x' và 'a' → null) → trigger không chạy
  if v_uid is null then
    r := r || '{"d_node_khac":"bo_qua"}'::jsonb;
  else
    v_node := null;
    v_node2 := 'sentinel';
    v_err := null;
    begin
      -- Tạm bật cp_place_off chỉ lúc insert node = null để tránh trigger INSERT v119 gán sẵn
      update public.settings
         set data = coalesce(data, '{}'::jsonb) || '{"cp_place_off": true}'::jsonb
       where id = 1;
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v121 null sang x', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, null)
      returning id into v_id;

      -- Tắt cp_place_off trước khi chạy 2 lệnh UPDATE cần kiểm
      update public.settings
         set data = coalesce(data, '{}'::jsonb) - 'cp_place_off'
       where id = 1;

      update public.cloud_phones
         set node = 'x'
       where id = v_id
      returning node into v_node;

      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v121 a sang null', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, 'a')
      returning id into v_id2;

      update public.cloud_phones
         set node = null
       where id = v_id2
      returning node into v_node2;

      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    update public.settings
       set data = v_old_settings
     where id = 1;

    if v_err is not null then
      r := r || jsonb_build_object('d_node_khac', 'SAI: ' || v_err);
    elsif v_node = 'x' and v_node2 is null then
      r := r || '{"d_node_khac":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object(
        'd_node_khac', 'SAI: n1=' || coalesce(v_node, 'null') || ' n2=' || coalesce(v_node2, 'null')
      );
    end if;
  end if;

  -- e) e_khac_pending: status khác pending ('creating') → giữ null
  update public.settings
     set data = coalesce(data, '{}'::jsonb) - 'cp_place_off'
   where id = 1;

  if v_uid is null then
    r := r || '{"e_khac_pending":"bo_qua"}'::jsonb;
  else
    v_node := 'sentinel';
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v121 khac pending', 3, 3, '720x1280', 30, 1, 'creating', 0, 0, '12', false, 'wait-old')
      returning id into v_id;

      update public.cloud_phones
         set node = null
       where id = v_id
      returning node into v_node;

      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    if v_err is not null then
      r := r || jsonb_build_object('e_khac_pending', 'SAI: ' || v_err);
    elsif v_node is null then
      r := r || '{"e_khac_pending":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object('e_khac_pending', 'SAI: node=' || v_node);
    end if;
  end if;

  update public.settings
     set data = v_old_settings
   where id = 1;

  raise exception 'KETQUA %', r;   -- luôn báo lỗi để mọi thay đổi trong bài kiểm tự hoàn tác
end
$$;
