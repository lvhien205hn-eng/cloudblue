-- =====================================================================================================
-- CloudBlue v119 — BÀI KIỂM (chạy trên prod, KHÔNG để lại gì)
-- -----------------------------------------------------------------------------------------------------
-- Cần chạy SAU cloudblue-v119-xep-may-chu-it-nguoi.sql (hoặc nối sau thân file đó, bỏ « commit; »).
-- Cả khối kết thúc bằng raise exception 'KETQUA …' → mọi dòng thêm / sửa thử (cloud_nodes, settings,
-- cloud_phones) tự hoàn tác hoàn toàn; kết quả nằm trong thông báo lỗi.
-- KHÔNG đụng tài khoản admin.
-- Đạt khi trigger_co = true, v = 119 và mọi ca là "dung" (hoặc "bo_qua" nếu hiện không có máy chủ
-- Android 12 đủ chỗ 3GB / 3 nhân), không có "SAI".
-- =====================================================================================================

do $$
declare
  v_cfg          jsonb := '{}'::jsonb;
  v_txt          text;
  v_cpu_max      numeric := 70;
  v_lag_max      numeric := 30;
  v_pick         text;
  v_want         text;
  v_avoid_pick   text;
  v_hot_pick     text;
  v_old_metrics  jsonb;
  v_old_settings jsonb;
  v_uid          uuid;
  v_pick_d       text;
  v_node_d       text;
  v_node_e       text;
  v_fixed_node   text;
  v_node_f       text;
  v_err          text;
  r              jsonb := '{}'::jsonb;
begin
  -- 0. Trạng thái trigger & dấu phiên bản
  r := r || jsonb_build_object(
    'trigger_co', exists (
      select 1 from pg_trigger
       where tgrelid = 'public.cloud_phones'::regclass
         and tgname = 'zz_cp_place'
         and not tgisinternal
    ),
    'v', (select data->'cp_place_v' from public.settings where id = 1)
  );

  -- Đọc ngưỡng cp_place độc lập để kiểm chéo ca a_chon
  select case when jsonb_typeof(s.data->'cp_place') = 'object' then s.data->'cp_place' else '{}'::jsonb end
    into v_cfg
    from public.settings s
   where s.id = 1;
  v_cfg := coalesce(v_cfg, '{}'::jsonb);

  v_txt := trim(coalesce(v_cfg->>'cpu_max', ''));
  if v_txt ~ '^[0-9]+(\.[0-9]+)?$' then
    v_cpu_max := least(95::numeric, greatest(30::numeric, v_txt::numeric));
  end if;
  v_txt := trim(coalesce(v_cfg->>'lag_max', ''));
  if v_txt ~ '^[0-9]+(\.[0-9]+)?$' then
    v_lag_max := least(40::numeric, greatest(0::numeric, v_txt::numeric));
  end if;

  -- a) a_chon: gọi _cp_place_pick('12', 3, 3) và đối chiếu với câu select độc lập cùng điều kiện + thứ tự
  v_pick := public._cp_place_pick('12', 3, 3);

  select n.id into v_want
    from public._cp_rooms('12', null) x
    join public.cloud_nodes n on n.id = x.node
   where x.room_ram >= 3
     and x.room_cpu >= 3
     and n.paused_at is null
     and (case when trim(coalesce(n.metrics->>'cpu_avg5', '')) ~ '^[0-9]+(\.[0-9]+)?$'
               then trim(n.metrics->>'cpu_avg5')::numeric else 0::numeric end) < v_cpu_max
     and (case when trim(coalesce(n.metrics->>'cpu_hot5', '')) ~ '^[0-9]+(\.[0-9]+)?$'
               then trim(n.metrics->>'cpu_hot5')::numeric else 0::numeric end) < 98
     and (case when trim(coalesce(n.metrics->>'lag_pen', '')) ~ '^[0-9]+(\.[0-9]+)?$'
               then trim(n.metrics->>'lag_pen')::numeric else 0::numeric end) <= v_lag_max
     and lower(coalesce(n.metrics->>'cpu_busy', '')) <> 'true'
     and lower(coalesce(n.metrics->>'ram_busy', '')) <> 'true'
     and lower(coalesce(n.metrics->'autopause'->>'hold', '')) <> 'true'
   order by
     (select count(distinct p.user_id)
        from public.cloud_phones p
       where p.node = n.id
         and p.status in ('pending', 'creating', 'active')
         and p.real_device is null) asc,
     case
       when coalesce(n.cap_ram, 0) <= 0 or coalesce(n.cap_cpu, 0) <= 0 then 100::numeric
       else 100::numeric * greatest(
         coalesce(n.alloc_ram, 0)::numeric / n.cap_ram::numeric,
         coalesce(n.alloc_cpu, 0)::numeric / n.cap_cpu::numeric
       )
     end asc,
     (case when trim(coalesce(n.metrics->>'lag_pen', '')) ~ '^[0-9]+(\.[0-9]+)?$'
           then trim(n.metrics->>'lag_pen')::numeric else 0::numeric end) asc,
     n.id asc
   limit 1;

  if v_want is null and v_pick is null then
    r := r || '{"a_chon":"bo_qua"}'::jsonb;
  elsif v_pick is not null and v_pick = v_want then
    r := r || '{"a_chon":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object(
      'a_chon', 'SAI: pick=' || coalesce(v_pick, 'null') || ' want=' || coalesce(v_want, 'null')
    );
  end if;

  -- b) b_tranh: truyền p_avoid = kết quả a → phải ra máy chủ khác (hoặc null nếu hết máy chủ thứ 2)
  if v_pick is null then
    r := r || '{"b_tranh":"bo_qua"}'::jsonb;
  else
    v_avoid_pick := public._cp_place_pick('12', 3, 3, v_pick);
    if v_avoid_pick is distinct from v_pick then
      r := r || '{"b_tranh":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object('b_tranh', 'SAI: van chon ' || coalesce(v_avoid_pick, 'null'));
    end if;
  end if;

  -- c) c_nong: đặt cpu_avg5 = 99 trên máy chủ kết quả a → pick phải né sang máy chủ khác (rồi khôi phục metrics)
  if v_pick is null then
    r := r || '{"c_nong":"bo_qua"}'::jsonb;
  else
    select metrics into v_old_metrics from public.cloud_nodes where id = v_pick;
    update public.cloud_nodes
       set metrics = jsonb_set(coalesce(metrics, '{}'::jsonb), '{cpu_avg5}', '99'::jsonb)
     where id = v_pick;

    v_hot_pick := public._cp_place_pick('12', 3, 3);

    update public.cloud_nodes
       set metrics = v_old_metrics
     where id = v_pick;

    if (v_avoid_pick is not null and v_hot_pick is not null and v_hot_pick <> v_pick)
       or (v_avoid_pick is null and v_hot_pick is null) then
      r := r || '{"c_nong":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object(
        'c_nong', 'SAI: hot_pick=' || coalesce(v_hot_pick, 'null') || ' old=' || v_pick
      );
    end if;
  end if;

  -- Chọn 1 user thường (KHÔNG đụng tài khoản admin) + lưu settings gốc
  select p.id into v_uid
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
   order by p.id
   limit 1;
  select data into v_old_settings from public.settings where id = 1;

  -- d) d_trigger: insert đơn pending node null → returning node khác null và bằng pick tính trước khi insert
  update public.settings
     set data = coalesce(data, '{}'::jsonb) - 'cp_place_off'
   where id = 1;
  v_pick_d := public._cp_place_pick('12', 3, 3);

  if v_uid is null or v_pick_d is null then
    r := r || '{"d_trigger":"bo_qua"}'::jsonb;
  else
    v_node_d := null;
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v119 trigger', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, null)
      returning node into v_node_d;
      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    if v_err is not null then
      r := r || jsonb_build_object('d_trigger', 'SAI: ' || v_err);
    elsif v_node_d is not null and v_node_d = v_pick_d then
      r := r || '{"d_trigger":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object(
        'd_trigger', 'SAI: node=' || coalesce(v_node_d, 'null') || ' want=' || v_pick_d
      );
    end if;
  end if;

  -- e) e_tat: bật cp_place_off = true → insert tương tự phải giữ node = null
  if v_uid is null or v_pick_d is null then
    r := r || '{"e_tat":"bo_qua"}'::jsonb;
  else
    update public.settings
       set data = coalesce(data, '{}'::jsonb) || '{"cp_place_off": true}'::jsonb
     where id = 1;
    v_node_e := null;
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v119 tat', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, null)
      returning node into v_node_e;
      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    update public.settings
       set data = v_old_settings
     where id = 1;

    if v_err is not null then
      r := r || jsonb_build_object('e_tat', 'SAI: ' || v_err);
    elsif v_node_e is null then
      r := r || '{"e_tat":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object('e_tat', 'SAI: node=' || v_node_e);
    end if;
  end if;

  -- f) f_co_san: insert với node có sẵn → trigger không được ghi đè, phải giữ nguyên
  update public.settings
     set data = coalesce(data, '{}'::jsonb) - 'cp_place_off'
   where id = 1;

  select id into v_fixed_node
    from public.cloud_nodes
   where v_pick_d is null or id <> v_pick_d
   order by id
   limit 1;
  v_fixed_node := coalesce(v_fixed_node, v_pick_d);

  if v_uid is null or v_pick_d is null or v_fixed_node is null then
    r := r || '{"f_co_san":"bo_qua"}'::jsonb;
  else
    v_node_f := null;
    v_err := null;
    begin
      insert into public.cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, node)
      values (v_uid, 'Kiem thu v119 co san', 3, 3, '720x1280', 30, 1, 'pending', 0, 0, '12', false, v_fixed_node)
      returning node into v_node_f;
      raise exception using errcode = 'P9999', message = 'UNDO_CASE';
    exception
      when sqlstate 'P9999' then null;
      when others then v_err := left(sqlerrm, 120);
    end;

    if v_err is not null then
      r := r || jsonb_build_object('f_co_san', 'SAI: ' || v_err);
    elsif v_node_f = v_fixed_node then
      r := r || '{"f_co_san":"dung"}'::jsonb;
    else
      r := r || jsonb_build_object(
        'f_co_san', 'SAI: node=' || coalesce(v_node_f, 'null') || ' want=' || v_fixed_node
      );
    end if;
  end if;

  update public.settings
     set data = v_old_settings
   where id = 1;

  raise exception 'KETQUA %', r;   -- luôn báo lỗi để mọi thay đổi trong bài kiểm tự hoàn tác
end
$$;
