-- =====================================================================================================
-- CloudBlue v128 (02/01/2027 · #172) — KIỂM THỬ (không để lại dấu)
--   Chạy SAU khi đã chạy blueroblox-site/supabase/cloudblue-v128-giam-gia-gia-han.sql.
--   Toàn bộ chạy trong 1 khối DO và kết thúc bằng raise exception 'KETQUA …' → tự ROLLBACK mọi thay đổi
--   (số dư, cài đặt, đơn hàng, máy, mã giảm giá tạm, tuỳ chọn tự gia hạn).
--   Đọc kết quả trong thông báo lỗi:
--     {"ok": true/false, "n": số ca, "fail": [{"ten", "mong", "thuc"}...], "dat": "tên ca | mong đợi | thực trừ" mỗi dòng 1 ca đạt}.
--   KHÔNG in tên / email / mã khách trong kết quả.
-- =====================================================================================================
do $t$
declare
  kq        jsonb := '[]'::jsonb;
  fails     jsonb := '[]'::jsonb;

  v_d_on    text := to_char((now() at time zone 'Asia/Ho_Chi_Minh')::date + 7, 'YYYY-MM-DD');
  v_d_past  text := to_char((now() at time zone 'Asia/Ho_Chi_Minh')::date - 1, 'YYYY-MM-DD');

  v_mode    text;
  v_mlabel  text;
  v_bal0    bigint;
  v_bal1    bigint;
  v_diff    bigint;
  v_base    bigint;
  v_ctv     bigint;
  v_exp     bigint;
  v_days    int;
  v_val     bigint;
  v_j       jsonb;
  v_jr      json;
  v_msg     text;

  -- Dữ liệu mượn thật trong DB
  v_pr      public.cloudphone_pricing;
  v_cp      public.cloud_phones;
  v_cp_ok   boolean := false;
  v_cp_base bigint := 0;

  v_rp      public.cloud_phones;
  v_rp_md   public.real_models;
  v_rp_ok   boolean := false;
  v_rp_base bigint := 0;

  v_vps     public.vps_machines;
  v_vps_p   public.products;
  v_vps_ok  boolean := false;
  v_vps_d   int := 30;
  v_vps_b   bigint := 0;

  v_pcr     public.pc_rentals;
  v_pcs     public.pc_settings;
  v_pc_p    public.products;
  v_pc_ok   boolean := false;
  v_pc_d    int := 1;
  v_pc_b    bigint := 0;

  v_vm      public.vm_vps;
  v_vms     public.vm_settings;
  v_vmp     public.vm_plans;
  v_vm_p    public.products;
  v_vm_ok   boolean := false;
  v_vm_d    int := 30;
  v_vm_b    bigint := 0;

  v_px      public.px_proxies;
  v_pxs     public.px_settings;
  v_px_ok   boolean := false;
  v_px_d    int := 1;
  v_px_b    bigint := 0;

  -- Biến phục vụ các ca bổ sung
  v_clone_id uuid;
  v_pct      int;
  v_cp_up    public.cloud_phones;
  v_nr       int;
  v_nc       int;
  v_nd       int;
  v_quote    bigint;
  v_raw      bigint;
  v_h        public.vm_hosts;
  v_u        jsonb;
  v_fr       int;
  v_dm       numeric;
  v_left_d   int;
  v_m1       public.vps_machines;
  v_m2       public.vps_machines;
  v_diff1    bigint;
  v_diff2    bigint;
  v_tcfg     jsonb;
  v_tuid     uuid;
  v_tand     text;
  v_trow     public.cloud_phones;
  v_rmod     text;
  v_rtopup   bigint;
  v_code     text := 'KTV128' || upper(substr(replace(gen_random_uuid()::text, '-', ''), 1, 6));
  v_n1       int;
  v_n2       int;
  v_pend0    int;
  v_pend1    int;
  v_pend2    int;
  v_ar_err   text;
  v_ar_gone  boolean;
  v_cp_ctv_s text;
  v_cp_ctv_d int;
  v_rp_ctv_s text;
  v_rp_ctv_d int;
  v_vps_ctvs text;
  v_vps_ctvd int;
  v_pk       jsonb;
  v_dk_cp    public.cloud_phones;
  v_dk_gb    int;
  v_dk_base  bigint;
begin
  -- Xoá header / cờ skip trước khi kiểm thử
  perform set_config('request.headers', '', true);
  perform set_config('cb.xmas_skip', '', true);

  -- ===================================================================================================
  -- 0. KIỂM TRA CÀI ĐẶT, QUYỀN HÀM _sale_apply VÀ HÀNG 'clone' KHÔNG GIẢM
  -- ===================================================================================================
  begin
    select coalesce((data->>'xmas_sale_renew_v')::int, 0), coalesce((data->>'auto_renew_v')::int, 0)
      into v_n1, v_n2
      from public.settings where id = 1;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'settings.data có xmas_sale_renew_v = 128 và auto_renew_v = 128',
      'mong', '128 / 128',
      'thuc', v_n1::text || ' / ' || v_n2::text,
      'dat', v_n1 = 128 and v_n2 = 128
    ));
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'settings.data có xmas_sale_renew_v = 128 và auto_renew_v = 128',
      'mong', '128 / 128', 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  begin
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'anon và authenticated không gọi trực tiếp được _sale_apply',
      'mong', 'false / false',
      'thuc', has_function_privilege('anon', 'public._sale_apply(bigint, text)', 'execute')::text
              || ' / ' || has_function_privilege('authenticated', 'public._sale_apply(bigint, text)', 'execute')::text,
      'dat', not has_function_privilege('anon', 'public._sale_apply(bigint, text)', 'execute')
             and not has_function_privilege('authenticated', 'public._sale_apply(bigint, text)', 'execute')
    ));
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'anon và authenticated không gọi trực tiếp được _sale_apply',
      'mong', 'false / false', 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  begin
    -- Bật giảm 20% để kiểm hàng 'clone' không giảm
    update public.settings
       set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
         'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
         'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
         'qty_disc', '{}'::jsonb
       )
     where id = 1;

    insert into public.products(cat, name, price)
    values ('clone', 'KT v128 clone tam', 100000)
    returning id into v_clone_id;

    v_pct := coalesce(public._xmas_pct('prod:' || v_clone_id::text), -1);
    v_val := public._sale_apply(100000, 'prod:' || v_clone_id::text);
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'hàng clone: _xmas_pct = 0 và _sale_apply giữ nguyên giá',
      'mong', '0 / 100000',
      'thuc', v_pct::text || ' / ' || v_val::text,
      'dat', v_pct = 0 and v_val = 100000
    ));
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'hàng clone: _xmas_pct = 0 và _sale_apply giữ nguyên giá',
      'mong', '0 / 100000', 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  -- ===================================================================================================
  -- 1. ĐT ĐÁM MÂY (cloudphone_renew): 3 tình huống (20% bật · tắt · quá ngày)
  -- ===================================================================================================
  begin
    select * into v_pr from public.cloudphone_pricing where id = 1;
    select cp.* into v_cp
      from public.cloud_phones cp
      join public.profiles u on u.id = cp.user_id
     where cp.real_device is null
       and not coalesce(cp.is_free, false)
       and not (coalesce(cp.locked, false) and (cp.locked_until is null or cp.locked_until > now()))
       and cp.status = 'active'
       and cp.expires_at > now() + interval '1 day'
       and cp.pending_ram is null and cp.pending_cpu is null
       and not public._cp_switching(cp)
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
     order by cp.created_at desc
     limit 1;
    v_cp_ok := found;
  exception when others then
    v_cp_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'ĐT đám mây: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_cp_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'ĐT đám mây (cloudphone_renew)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    v_cp_base := (v_cp.ram::bigint * v_pr.price_ram_gb_day + v_cp.cpu::bigint * v_pr.price_cpu_day) * 1;
    select coalesce(ctv_status, 'none'), coalesce(ctv_discount, 0) into v_cp_ctv_s, v_cp_ctv_d from public.profiles where id = v_cp.user_id;
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_cp.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_cp.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_cp.user_id::text, 'role', 'authenticated')::text, true);

        v_ctv := public._ctv_price(v_cp.user_id, v_cp_base);
        v_exp := case when v_mode = 'on20' then (v_ctv * 80) / 100 else v_ctv end;
        select balance into v_bal0 from public.profiles where id = v_cp.user_id;
        perform public.cloudphone_renew(v_cp.id, 1, null, false);
        select balance into v_bal1 from public.profiles where id = v_cp.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'cloudphone_renew · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'cloudphone_renew · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;
  end if;

  -- ===================================================================================================
  -- 2. MÁY THẬT (realphone_renew): 3 tình huống (20% bật · tắt · quá ngày)
  -- ===================================================================================================
  begin
    select cp.* into v_rp
      from public.cloud_phones cp
      join public.profiles u on u.id = cp.user_id
      join public.real_models md on md.id = cp.real_model
     where cp.real_device is not null
       and not coalesce(cp.real_test, false)
       and not (coalesce(cp.locked, false) and (cp.locked_until is null or cp.locked_until > now()))
       and cp.status = 'active'
       and cp.expires_at > now() + interval '1 day'
       and md.price_day > 0
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
     order by cp.created_at desc
     limit 1;
    v_rp_ok := found;
    if v_rp_ok then
      select * into v_rp_md from public.real_models where id = v_rp.real_model;
    end if;
  exception when others then
    v_rp_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'Máy thật: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_rp_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'Máy thật (realphone_renew)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    v_rp_base := public._real_unit_total(v_rp_md.id, v_rp_md.price_day, 1);
    select coalesce(ctv_status, 'none'), coalesce(ctv_discount, 0) into v_rp_ctv_s, v_rp_ctv_d from public.profiles where id = v_rp.user_id;
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_rp.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_rp.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_rp.user_id::text, 'role', 'authenticated')::text, true);

        v_ctv := public._rp_ctv(v_rp.user_id, v_rp_base);
        v_exp := case when v_mode = 'on20' then (v_ctv * 80) / 100 else v_ctv end;
        select balance into v_bal0 from public.profiles where id = v_rp.user_id;
        perform public.realphone_renew(v_rp.id, 1, null, false);
        select balance into v_bal1 from public.profiles where id = v_rp.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'realphone_renew · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'realphone_renew · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;
  end if;

  -- ===================================================================================================
  -- 3. VPS THỦ CÔNG (renew_vps): 3 tình huống + giữ renew_price = giá gốc, 2 lần liền không giảm chồng
  -- ===================================================================================================
  begin
    select vm.* into v_vps
      from public.vps_machines vm
      join public.profiles u on u.id = vm.user_id
      left join public.products pr on pr.id = vm.product_id
     where vm.status = 'active'
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
       and (vm.product_id is null or coalesce(pr.cat, '') <> 'clone')
       and (
         (pr.id is not null and (pr.price > 0 or jsonb_array_length(coalesce(pr.plans, '[]'::jsonb)) > 0))
         or (pr.id is null and coalesce(vm.renew_price, 0) > 0)
       )
     order by vm.created_at desc
     limit 1;
    v_vps_ok := found;
    if v_vps_ok then
      v_vps_p := null;
      if v_vps.product_id is not null then
        select * into v_vps_p from public.products where id = v_vps.product_id;
      end if;
      if v_vps_p.id is not null then
        if jsonb_array_length(coalesce(v_vps_p.plans, '[]'::jsonb)) > 0 then
          select (x->>'days')::int, (x->>'price')::bigint into v_vps_d, v_vps_b
            from jsonb_array_elements(v_vps_p.plans) x
           where coalesce(x->>'days', '') ~ '^[0-9]+$' and (x->>'days')::int >= 1
             and coalesce(x->>'price', '') ~ '^[0-9]+$' and (x->>'price')::bigint > 0
           order by ((x->>'days')::int = coalesce(v_vps.plan_days, -1)) desc, (x->>'days')::int asc
           limit 1;
          if v_vps_b is null then
            v_vps_d := greatest(1, coalesce(v_vps.plan_days, 30));
            v_vps_b := v_vps_p.price;
          end if;
        else
          v_vps_d := greatest(1, coalesce(v_vps.plan_days, 30));
          v_vps_b := v_vps_p.price;
        end if;
      else
        v_vps_d := greatest(1, coalesce(v_vps.plan_days, 30));
        v_vps_b := v_vps.renew_price;
      end if;
      if coalesce(v_vps_b, 0) <= 0 then v_vps_ok := false; end if;
    end if;
  exception when others then
    v_vps_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'VPS thủ công: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_vps_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'VPS thủ công (renew_vps)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    select coalesce(ctv_status, 'none'), coalesce(ctv_discount, 0) into v_vps_ctvs, v_vps_ctvd from public.profiles where id = v_vps.user_id;
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_vps.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_vps.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_vps.user_id::text, 'role', 'authenticated')::text, true);

        v_ctv := public._ctv_price(v_vps.user_id, v_vps_b);
        v_exp := case when v_mode = 'on20' then (v_ctv * 80) / 100 else v_ctv end;
        select balance into v_bal0 from public.profiles where id = v_vps.user_id;
        perform public.renew_vps(v_vps.id, v_vps_d, null);
        select balance into v_bal1 from public.profiles where id = v_vps.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'renew_vps · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'renew_vps · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;

    -- Gia hạn 2 lần liền khi giảm 20%: renew_price giữ nguyên = giá gốc và lần 2 không giảm chồng
    begin
      update public.settings
         set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
           'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
           'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
           'qty_disc', '{}'::jsonb
         )
       where id = 1;
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_vps.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_vps.user_id::text, 'role', 'authenticated')::text, true);

      v_ctv := public._ctv_price(v_vps.user_id, v_vps_b);
      v_exp := (v_ctv * 80) / 100;

      select balance into v_bal0 from public.profiles where id = v_vps.user_id;
      v_m1 := public.renew_vps(v_vps.id, v_vps_d, null);
      select balance into v_bal1 from public.profiles where id = v_vps.user_id;
      v_diff1 := v_bal0 - v_bal1;

      select balance into v_bal0 from public.profiles where id = v_vps.user_id;
      v_m2 := public.renew_vps(v_vps.id, v_vps_d, null);
      select balance into v_bal1 from public.profiles where id = v_vps.user_id;
      v_diff2 := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'renew_vps: giữ renew_price = giá gốc và 2 lần liền không giảm chồng',
        'mong', 'rp=' || v_vps_b::text || ', l1=' || v_exp::text || ', l2=' || v_exp::text,
        'thuc', 'rp1=' || coalesce(v_m1.renew_price, -1)::text || ', rp2=' || coalesce(v_m2.renew_price, -1)::text
                || ', l1=' || v_diff1::text || ', l2=' || v_diff2::text,
        'dat', v_m1.renew_price = v_vps_b and v_m2.renew_price = v_vps_b
               and v_diff1 = v_exp and v_diff2 = v_exp
      ));
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'renew_vps: giữ renew_price = giá gốc và 2 lần liền không giảm chồng',
        'mong', coalesce(v_vps_b, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- ===================================================================================================
  -- 4. VPS GPU / PC (pc_my_renew): 3 tình huống (20% bật · tắt · quá ngày)
  -- ===================================================================================================
  begin
    select * into v_pcs from public.pc_settings where id = 1;
    if found and v_pcs.sell_product is not null then
      select * into v_pc_p from public.products where id = v_pcs.sell_product and coalesce(cat, '') <> 'clone';
      if found then
        select r.* into v_pcr
          from public.pc_rentals r
          join public.profiles u on u.id = r.user_id
         where r.state = 'active'
           and r.pc_id is not null
           and coalesce(u.role, '') <> 'admin'
           and not coalesce(u.locked, false)
         order by r.id desc
         limit 1;
        v_pc_ok := found;
      end if;
    end if;
    if v_pc_ok then
      if jsonb_array_length(coalesce(v_pc_p.plans, '[]'::jsonb)) > 0 then
        select (x->>'days')::int, (x->>'price')::bigint into v_pc_d, v_pc_b
          from jsonb_array_elements(v_pc_p.plans) x
         where coalesce(x->>'days', '') ~ '^[0-9]+$' and (x->>'days')::int >= 1
           and coalesce(x->>'price', '') ~ '^[0-9]+$' and (x->>'price')::bigint > 0
         order by (x->>'days')::int asc
         limit 1;
      else
        v_pc_d := 1;
        v_pc_b := v_pc_p.price;
      end if;
      if coalesce(v_pc_b, 0) <= 0 then v_pc_ok := false; end if;
    end if;
  exception when others then
    v_pc_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'PC / VPS GPU: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_pc_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'PC / VPS GPU (pc_my_renew)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    if v_pc_p.manual and coalesce(v_pc_p.manual_stock, 0) < 5 then
      update public.products set manual_stock = coalesce(manual_stock, 0) + 5 where id = v_pc_p.id;
    end if;
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_pcr.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_pcr.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_pcr.user_id::text, 'role', 'authenticated')::text, true);

        v_ctv := public._ctv_price(v_pcr.user_id, v_pc_b);
        v_exp := case when v_mode = 'on20' then (v_ctv * 80) / 100 else v_ctv end;
        select balance into v_bal0 from public.profiles where id = v_pcr.user_id;
        perform public.pc_my_renew(v_pcr.pc_id, v_pc_d, null);
        select balance into v_bal1 from public.profiles where id = v_pcr.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'pc_my_renew · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'pc_my_renew · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;
  end if;

  -- ===================================================================================================
  -- 5. VPS NVMe (vm_my_renew: 3 tình huống + vm_my_upgrade p_dry)
  -- ===================================================================================================
  begin
    select * into v_vms from public.vm_settings where id = 1;
    select v.* into v_vm
      from public.vm_vps v
      join public.profiles u on u.id = v.user_id
     where v.status = 'running'
       and v.started_at is not null
       and v.inst_done >= v.inst_gen
       and v.cfg_done >= v.cfg_gen
       and v.expires_at > now() + interval '1 day'
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
     order by v.id desc
     limit 1;
    v_vm_ok := found;
    if v_vm_ok then
      v_vmp := null;
      v_vm_p := null;
      select * into v_vmp from public.vm_plans where id = v_vm.plan and v_vm.plan <> 'custom';
      if v_vmp.id is not null and v_vmp.product_id is not null
         and v_vmp.cores = v_vm.cores and v_vmp.ram_mb = v_vm.ram_mb
         and v_vm.disk_gb >= v_vmp.disk_gb
         and v_vm.disk_gb <= greatest(v_vmp.disk_gb, coalesce(v_vmp.disk_free_gb, v_vms.disk_free_gb)) then
        select * into v_vm_p from public.products where id = v_vmp.product_id;
        if v_vm_p.id is not null and jsonb_array_length(coalesce(v_vm_p.plans, '[]'::jsonb)) > 0 then
          select (x->>'days')::int, (x->>'price')::bigint into v_vm_d, v_vm_b
            from jsonb_array_elements(v_vm_p.plans) x
           where coalesce(x->>'days', '') ~ '^[0-9]+$' and (x->>'days')::int >= 1
             and coalesce(x->>'price', '') ~ '^[0-9]+$' and (x->>'price')::bigint > 0
             and public._vm_quote(v_vm.plan, v_vm.cores, v_vm.ram_mb, v_vm.disk_gb, (x->>'days')::int) is not null
           order by (x->>'days')::int asc
           limit 1;
        elsif v_vm_p.id is not null then
          v_vm_d := 30;
          v_vm_b := v_vm_p.price;
        end if;
        if v_vm_p.id is not null and v_vm_p.manual and coalesce(v_vm_p.manual_stock, 0) < 5 then
          update public.products set manual_stock = coalesce(manual_stock, 0) + 5 where id = v_vm_p.id;
        end if;
      else
        foreach v_days in array array[30, 15, 7, 1] loop
          v_vm_b := public._vm_quote(v_vm.plan, v_vm.cores, v_vm.ram_mb, v_vm.disk_gb, v_days);
          if coalesce(v_vm_b, 0) > 0 then v_vm_d := v_days; exit; end if;
        end loop;
        if v_vms.custom_product is not null then
          update public.products set manual_stock = greatest(coalesce(manual_stock, 0), 5)
           where id = v_vms.custom_product and manual;
        end if;
      end if;
      if coalesce(v_vm_b, 0) <= 0 then v_vm_ok := false; end if;
    end if;
  exception when others then
    v_vm_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'VPS NVMe: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_vm_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'VPS NVMe (vm_my_renew)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_vm.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_vm.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_vm.user_id::text, 'role', 'authenticated')::text, true);

        v_ctv := public._ctv_price(v_vm.user_id, v_vm_b);
        v_exp := case when v_mode = 'on20' then (v_ctv * 80) / 100 else v_ctv end;
        select balance into v_bal0 from public.profiles where id = v_vm.user_id;
        perform public.vm_my_renew(v_vm.id, v_vm_d, null);
        select balance into v_bal1 from public.profiles where id = v_vm.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'vm_my_renew · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'vm_my_renew · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;

    -- Ca vm_my_upgrade p_dry: kiểm price / list_price / sale_pct
    begin
      select * into v_vm from public.vm_vps where id = v_vm.id;
      select * into v_h from public.vm_hosts where id = v_vm.host;
      v_fr := public._vm_free(v_vm.plan, v_vm.cores, v_vm.ram_mb);
      v_nc := v_vm.cores;
      v_nr := ceil(v_vm.ram_mb / 1024.0)::int;
      v_nd := v_vm.disk_gb;

      if v_vms.upgrade_on and v_h.id is not null and v_h.status in ('ready', 'maint')
         and v_h.last_seen is not null and v_h.last_seen >= now() - interval '3 minutes' then
        v_u := public._vm_used(v_h.id);
        if v_vms.unit_cpu > 0 and v_vm.cores + 1 <= v_vms.max_cores
           and (v_u->>'cores')::numeric + 1 <= public._vm_num(v_h.info, 'threads') * v_vms.cpu_over
           and v_vm.cores + 1 <= public._vm_num(v_h.info, 'threads') then
          v_nc := v_vm.cores + 1;
        elsif v_vms.unit_ram > 0 and v_nr + 1 <= v_vms.max_ram_gb
           and (v_u->>'ram_mb')::numeric + 1024 <= public._vm_num(v_h.info, 'ram_mb') - v_vms.ram_reserve_mb then
          v_nr := v_nr + 1;
        elsif v_vms.unit_disk > 0 and greatest(v_vm.disk_gb, v_fr) + 10 <= v_vms.max_disk_gb
           and (v_u->>'disk_gb')::numeric + (greatest(v_vm.disk_gb, v_fr) + 10 - v_vm.disk_gb) <= public._vm_num(v_h.info, 'disk_gb') * v_vms.disk_over then
          v_nd := greatest(v_vm.disk_gb, v_fr) + 10;
        end if;
      end if;

      if v_nc = v_vm.cores and v_nr = ceil(v_vm.ram_mb / 1024.0)::int and v_nd = v_vm.disk_gb then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'vm_my_upgrade p_dry (price / list_price / sale_pct)', 'mong', 'bỏ qua',
          'thuc', 'bỏ qua: không có mục phù hợp (host offline hoặc hết biên nâng cấp)', 'dat', true
        ));
      else
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_vm.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_vm.user_id::text, 'role', 'authenticated')::text, true);

        v_dm := (v_nc - v_vm.cores) * v_vms.unit_cpu + (v_nr * 1024 - v_vm.ram_mb) / 1024.0 * v_vms.unit_ram
                + (greatest(0, v_nd - v_fr) - greatest(0, v_vm.disk_gb - v_fr)) * v_vms.unit_disk;
        v_left_d := greatest(1, ceil(extract(epoch from v_vm.expires_at - now()) / 86400.0)::int);
        v_raw := case when v_dm <= 0 then 0 else greatest(1000, (round(v_dm * v_left_d / 30.0 / 1000.0) * 1000)::bigint) end;
        v_ctv := case when v_raw <= 0 then 0 else public._ctv_price(v_vm.user_id, v_raw) end;
        v_exp := case when v_raw <= 0 then 0 else (v_ctv * 80) / 100 end;

        update public.vm_settings set cpu_over = 1000, disk_over = 1000, ram_reserve_mb = -100000000 where id = 1;   -- nới chỗ trong giao dịch thử: chỉ kiểm giá, không kiểm sức chứa
        v_j := public.vm_my_upgrade(v_vm.id, v_nc, v_nr, v_nd, null, true);
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'vm_my_upgrade p_dry · giảm 20% bật (price / list_price / sale_pct)',
          'mong', 'price=' || v_exp::text || ', list=' || v_ctv::text || ', pct=20',
          'thuc', 'price=' || coalesce(v_j->>'price', '?') || ', list=' || coalesce(v_j->>'list_price', '?')
                  || ', pct=' || coalesce(v_j->>'sale_pct', '?'),
          'dat', coalesce((v_j->>'ok')::boolean, false) and coalesce((v_j->>'dry')::boolean, false)
                 and (v_j->>'price')::bigint = v_exp
                 and (v_j->>'list_price')::bigint = v_ctv
                 and (v_j->>'sale_pct')::int = 20
        ));

        -- Tắt giảm → sale_pct = 0, price = list_price
        update public.settings set data = coalesce(data, '{}'::jsonb) || '{"xmas_sale": false}'::jsonb where id = 1;
        v_j := public.vm_my_upgrade(v_vm.id, v_nc, v_nr, v_nd, null, true);
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'vm_my_upgrade p_dry · tắt giảm (price = list_price, sale_pct = 0)',
          'mong', 'price=' || v_ctv::text || ', list=' || v_ctv::text || ', pct=0',
          'thuc', 'price=' || coalesce(v_j->>'price', '?') || ', list=' || coalesce(v_j->>'list_price', '?')
                  || ', pct=' || coalesce(v_j->>'sale_pct', '?'),
          'dat', (v_j->>'price')::bigint = v_ctv and (v_j->>'list_price')::bigint = v_ctv and (v_j->>'sale_pct')::int = 0
        ));

        update public.settings set data = coalesce(data, '{}'::jsonb) || '{"xmas_sale": true}'::jsonb where id = 1;
        -- Nâng cấp thật: số tiền trừ đúng bằng 'price' đã báo trước
        select balance into v_bal0 from public.profiles where id = v_vm.user_id;
        perform public.vm_my_upgrade(v_vm.id, v_nc, v_nr, v_nd, null, false);
        select balance into v_bal1 from public.profiles where id = v_vm.user_id;
        kq := kq || jsonb_build_array(jsonb_build_object('ten', 'vm_my_upgrade nâng cấp thật trừ đúng giá báo trước', 'mong', v_exp, 'thuc', v_bal0 - v_bal1, 'dat', v_bal0 - v_bal1 = v_exp));
      end if;
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'vm_my_upgrade p_dry (price / list_price / sale_pct)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- ===================================================================================================
  -- 6. PROXY (px_my_renew): 3 tình huống (20% bật · tắt · quá ngày)
  -- ===================================================================================================
  begin
    select * into v_pxs from public.px_settings where id = 1;
    select px.* into v_px
      from public.px_proxies px
      join public.profiles u on u.id = px.user_id
     where px.status = 'active'
       and px.locked_at is null
       and px.expires_at > now() - make_interval(hours => v_pxs.grace_h)
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
     order by px.id desc
     limit 1;
    v_px_ok := found;
    if v_px_ok then
      select e.key::int, e.value::bigint into v_px_d, v_px_b
        from jsonb_each_text(coalesce(v_pxs.prices -> v_px.kind -> v_px.share::text, '{}'::jsonb)) e
       where e.key ~ '^[0-9]{1,3}$' and e.key::int between 1 and 365
         and e.value ~ '^[0-9]{1,10}$' and e.value::bigint > 0
       order by e.key::int asc
       limit 1;
      if coalesce(v_px_b, 0) <= 0 then v_px_ok := false; end if;
    end if;
  exception when others then
    v_px_ok := false;
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'Proxy: tìm mục phù hợp', 'mong', 'tìm được',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  if not v_px_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'Proxy (px_my_renew)', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
    ));
  else
    if v_pxs.product is not null then
      update public.products set manual_stock = greatest(coalesce(manual_stock, 0), 5)
       where id = v_pxs.product and manual;
    end if;
    perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
    update public.profiles set balance = 100000000 where id = v_px.user_id;

    foreach v_mode in array array['on20', 'off', 'expired'] loop
      v_mlabel := case v_mode when 'on20' then 'giảm 20% bật' when 'off' then 'tắt giảm' else 'quá ngày tự tắt' end;
      begin
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', v_mode <> 'off',
             'xmas_sale_pct', 20,
             'xmas_sale_until', case when v_mode = 'expired' then v_d_past else v_d_on end,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_px.user_id::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_px.user_id::text, 'role', 'authenticated')::text, true);

        v_exp := case when v_mode = 'on20'
                      then public._ctv_price(v_px.user_id, greatest(1000::bigint, (v_px_b * 80) / 100))
                      else public._ctv_price(v_px.user_id, v_px_b) end;
        select balance into v_bal0 from public.profiles where id = v_px.user_id;
        perform public.px_my_renew(v_px.id, v_px_d, null);
        select balance into v_bal1 from public.profiles where id = v_px.user_id;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'px_my_renew · ' || v_mlabel,
          'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
        ));
      exception when others then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'px_my_renew · ' || v_mlabel,
          'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
        ));
      end;
    end loop;
  end if;

  -- ===================================================================================================
  -- 7. NÂNG CẤP ĐT ĐÁM MÂY (cloudphone_upgrade + cloudphone_upgrade_quote khớp từng đồng)
  --    + MUA THÊM BỘ NHỚ (cloudphone_disk_buy nếu đang bật)
  -- ===================================================================================================
  begin
    select * into v_pr from public.cloudphone_pricing where id = 1;
    select cp.* into v_cp_up
      from public.cloud_phones cp
      join public.profiles u on u.id = cp.user_id
      left join public.cloud_nodes nd on nd.id = cp.node
     where cp.real_device is null
       and not coalesce(cp.is_free, false)
       and not (coalesce(cp.locked, false) and (cp.locked_until is null or cp.locked_until > now()))
       and cp.status = 'active'
       and cp.expires_at > now() + interval '1 day'
       and cp.pending_ram is null and cp.pending_cpu is null
       and not public._cp_switching(cp)
       and coalesce(u.role, '') <> 'admin'
       and not coalesce(u.locked, false)
       and (
         (cp.ram + 1 <= public._and_max(v_pr, cp.android, 'ram')
          and (nd.id is null or greatest(coalesce(nd.cap_ram, 0) - coalesce(nd.alloc_ram, 0), 0) >= 1))
         or
         (cp.cpu + 1 <= public._and_max(v_pr, cp.android, 'cpu')
          and (nd.id is null or greatest(coalesce(nd.cap_cpu, 0) - coalesce(nd.alloc_cpu, 0), 0) >= 1))
       )
     order by coalesce(cp.id = v_cp.id, false) desc, cp.created_at desc
     limit 1;

    if not found then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_upgrade + cloudphone_upgrade_quote', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
      ));
    else
      v_nr := v_cp_up.ram;
      v_nc := v_cp_up.cpu;
      if v_cp_up.ram + 1 <= public._and_max(v_pr, v_cp_up.android, 'ram')
         and not exists (select 1 from public.cloud_nodes nd where nd.id = v_cp_up.node and greatest(coalesce(nd.cap_ram, 0) - coalesce(nd.alloc_ram, 0), 0) < 1) then
        v_nr := v_cp_up.ram + 1;
      else
        v_nc := v_cp_up.cpu + 1;
      end if;

      update public.settings
         set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
           'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
           'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
           'qty_disc', '{}'::jsonb
         )
       where id = 1;
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
      update public.profiles set balance = 100000000 where id = v_cp_up.user_id;
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_cp_up.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_cp_up.user_id::text, 'role', 'authenticated')::text, true);

      v_raw := round(((greatest(v_nr - v_cp_up.ram, 0)::numeric * v_pr.price_ram_gb_day)
                      + (greatest(v_nc - v_cp_up.cpu, 0)::numeric * v_pr.price_cpu_day))
                     * greatest(0, extract(epoch from (v_cp_up.expires_at - now())) / 86400.0))::bigint;
      v_ctv := public._ctv_price(v_cp_up.user_id, v_raw);
      v_exp := (v_ctv * 80) / 100;

      v_quote := public.cloudphone_upgrade_quote(v_cp_up.id, v_nr, v_nc);
      select balance into v_bal0 from public.profiles where id = v_cp_up.user_id;
      perform public.cloudphone_upgrade(v_cp_up.id, v_nr, v_nc, null);
      select balance into v_bal1 from public.profiles where id = v_cp_up.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_upgrade + cloudphone_upgrade_quote khớp từng đồng (giảm 20%)',
        'mong', 'quote=' || v_exp::text || ', tru=' || v_exp::text,
        'thuc', 'quote=' || coalesce(v_quote, -1)::text || ', tru=' || v_diff::text,
        'dat', v_quote = v_exp and v_diff = v_quote
      ));
    end if;
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'cloudphone_upgrade + cloudphone_upgrade_quote khớp từng đồng (giảm 20%)',
      'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  -- Mua thêm bộ nhớ (cloudphone_disk_buy) nếu cửa hàng bộ nhớ đang bật và có máy MuMu phù hợp
  begin
    select * into v_pr from public.cloudphone_pricing where id = 1;
    v_pk := null;
    if coalesce(v_pr.disk_shop_on, false) and jsonb_typeof(v_pr.disk_pkgs) = 'array' then
      select x into v_pk
        from jsonb_array_elements(v_pr.disk_pkgs) x
       where jsonb_typeof(x) = 'object' and coalesce(x->>'gb', '') ~ '^\d{1,3}$' and (x->>'gb')::int >= 1
         and coalesce(x->>'price', '') ~ '^\d{1,10}$' and (x->>'price')::bigint > 0
       order by (x->>'gb')::int asc
       limit 1;
    end if;
    if v_pk is not null then
      v_dk_gb := (v_pk->>'gb')::int;
      v_dk_base := (v_pk->>'price')::bigint;
      select cp.* into v_dk_cp
        from public.cloud_phones cp
        join public.profiles u on u.id = cp.user_id
        join public.cloud_nodes nd on nd.id = cp.node
       where cp.real_device is null
         and not coalesce(cp.is_free, false)
         and not (coalesce(cp.locked, false) and (cp.locked_until is null or cp.locked_until > now()))
         and cp.status = 'active' and cp.expires_at > now() + interval '1 day'
         and cp.pending_disk is null and not public._cp_switching(cp)
         and lower(coalesce(nd.engine, '')) = 'mumu'
         and greatest(public._disk_free(v_pr, cp.ram) + coalesce(cp.disk_extra, 0) + v_dk_gb, coalesce(cp.disk_gb, 0) + v_dk_gb) <= coalesce(v_pr.disk_max_gb, 64)
         and coalesce(u.role, '') <> 'admin' and not coalesce(u.locked, false)
       order by cp.created_at desc
       limit 1;
    end if;
    if v_pk is null or v_dk_cp.id is null then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_disk_buy · giảm 20% bật', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: không có mục phù hợp', 'dat', true
      ));
    else
      update public.settings
         set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
           'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
           'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
           'qty_disc', '{}'::jsonb
         )
       where id = 1;
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
      update public.profiles set balance = 100000000 where id = v_dk_cp.user_id;
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_dk_cp.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_dk_cp.user_id::text, 'role', 'authenticated')::text, true);

      v_ctv := public._ctv_price(v_dk_cp.user_id, v_dk_base);
      v_exp := (v_ctv * 80) / 100;
      select balance into v_bal0 from public.profiles where id = v_dk_cp.user_id;
      perform public.cloudphone_disk_buy(v_dk_cp.id, v_dk_gb);
      select balance into v_bal1 from public.profiles where id = v_dk_cp.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_disk_buy · giảm 20% bật',
        'mong', v_exp, 'thuc', v_diff, 'dat', v_diff = v_exp
      ));
    end if;
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'cloudphone_disk_buy · giảm 20% bật',
      'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  -- ===================================================================================================
  -- 8. GÓI TEST (cloudphone_order_test & realphone_order_test — nếu đang bật)
  -- ===================================================================================================
  begin
    v_tcfg := public._cp_test_cfg();
    if coalesce(v_tcfg->>'on', '') <> 'true'
       or coalesce(v_tcfg->>'price', '') !~ '^[0-9]{1,10}$'
       or (v_tcfg->>'price')::bigint <= 0 then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: gói test ĐT đám mây đang tắt hoặc 0đ', 'dat', true
      ));
    else
      v_base := (v_tcfg->>'price')::bigint;
      v_tand := coalesce(
        nullif(trim(coalesce(v_tcfg->>'android', '')), ''),
        nullif(trim(split_part(coalesce(v_pr.android_versions, '9'), ',', 1)), ''),
        '9'
      );
      select p.id into v_tuid
        from public.profiles p
       where coalesce(p.role, '') <> 'admin'
         and not coalesce(p.locked, false)
         and not exists (select 1 from public.cloud_phones cp where cp.user_id = p.id and cp.test_pkg)
         and not exists (select 1 from public.cloud_phones cp where cp.user_id = p.id and cp.status in ('pending', 'creating', 'active', 'expired', 'cancelling'))
       order by p.created_at desc
       limit 1;
      if v_tuid is null then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'cloudphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
          'thuc', 'bỏ qua: không có tài khoản chưa dùng gói test', 'dat', true
        ));
      else
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
        update public.profiles set balance = 100000000 where id = v_tuid;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_tuid::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_tuid::text, 'role', 'authenticated')::text, true);

        v_exp := (v_base * 80) / 100;
        select balance into v_bal0 from public.profiles where id = v_tuid;
        v_trow := public.cloudphone_order_test(v_tand, '720x1280', 30, 'KT v128');
        select balance into v_bal1 from public.profiles where id = v_tuid;
        v_diff := v_bal0 - v_bal1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'cloudphone_order_test · giảm 20% bật',
          'mong', 'tru=' || v_exp::text || ', paid=' || v_exp::text,
          'thuc', 'tru=' || v_diff::text || ', paid=' || coalesce(v_trow.paid, -1)::text,
          'dat', v_diff = v_exp and v_trow.paid = v_exp
        ));
      end if;
    end if;
  exception when others then
    v_msg := sqlerrm;
    if v_msg ~ 'OUT_OF_CAPACITY|OUT_OF_STOCK|SERVER_OFFLINE|TEST_OFF|TEST_USED|MAINTENANCE' then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: ' || left(v_msg, 120), 'dat', true
      ));
    else
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'cloudphone_order_test · giảm 20% bật',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(v_msg, 160), 'dat', false
      ));
    end if;
  end;

  begin
    v_tcfg := public._real_test_cfg();
    if coalesce(v_tcfg->>'on', '') <> 'true'
       or coalesce(v_tcfg->>'price', '') !~ '^[0-9]{1,10}$'
       or (v_tcfg->>'price')::bigint <= 0 then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'realphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: gói test máy thật đang tắt hoặc 0đ', 'dat', true
      ));
    else
      v_base := (v_tcfg->>'price')::bigint;
      v_rtopup := case when coalesce(v_tcfg->>'min_topup', '') ~ '^[0-9]{1,12}$' then (v_tcfg->>'min_topup')::bigint else 100000 end;
      v_rmod := nullif(trim(coalesce(v_tcfg->>'model', '')), '');
      select m.id into v_rmod
        from public.real_models m
       where m.active
         and (v_rmod is null or m.id = v_rmod)
         and exists (
           select 1 from public.real_devices d
            where d.model_id = m.id and d.status = 'ready' and d.phone_id is null
              and d.node is not null and d.serial is not null and d.last_seen > now() - interval '3 minutes'
         )
       order by m.sort, m.name
       limit 1;

      select p.id into v_tuid
        from public.profiles p
       where coalesce(p.role, '') <> 'admin'
         and not coalesce(p.locked, false)
         and not exists (select 1 from public.cloud_phones cp where cp.user_id = p.id and cp.real_test = true and cp.status <> 'error')
       order by p.created_at desc
       limit 1;

      if v_rmod is null or v_tuid is null then
        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'realphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
          'thuc', 'bỏ qua: không có máy thật sẵn hoặc tài khoản chưa dùng', 'dat', true
        ));
      else
        if v_rtopup > 0 then
          insert into public.topups(user_id, memo, amount, status, done_at)
          values (v_tuid, 'KTV128_' || substr(replace(gen_random_uuid()::text, '-', ''), 1, 10), v_rtopup, 'done', now());
        end if;
        update public.settings
           set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
             'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
             'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
             'qty_disc', '{}'::jsonb
           )
         where id = 1;
        perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
        update public.profiles set balance = 100000000 where id = v_tuid;
        perform set_config('cb.xmas_skip', '', true);
        perform set_config('request.jwt.claim.sub', v_tuid::text, true);
        perform set_config('request.jwt.claims', jsonb_build_object('sub', v_tuid::text, 'role', 'authenticated')::text, true);

        v_exp := (v_base * 80) / 100;
        select balance into v_bal0 from public.profiles where id = v_tuid;
        v_trow := public.realphone_order_test(v_rmod, 'KT v128');
        select balance into v_bal1 from public.profiles where id = v_tuid;
        v_diff := v_bal0 - v_bal1;
        select amount into v_val from public.cp_sales where phone_id = v_trow.id order by id desc limit 1;

        kq := kq || jsonb_build_array(jsonb_build_object(
          'ten', 'realphone_order_test · giảm 20% bật (balance + paid + cp_sales)',
          'mong', 'tru=' || v_exp::text || ', paid=' || v_exp::text || ', sale=' || v_exp::text,
          'thuc', 'tru=' || v_diff::text || ', paid=' || coalesce(v_trow.paid, -1)::text || ', sale=' || coalesce(v_val, -1)::text,
          'dat', v_diff = v_exp and v_trow.paid = v_exp and v_val = v_exp
        ));
      end if;
    end if;
  exception when others then
    v_msg := sqlerrm;
    if v_msg ~ 'REAL_OUT|REAL_TEST_OFF|REAL_OFF|REAL_TEST_USED|MAINTENANCE' then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'realphone_order_test · giảm 20% bật', 'mong', 'bỏ qua',
        'thuc', 'bỏ qua: ' || left(v_msg, 120), 'dat', true
      ));
    else
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'realphone_order_test · giảm 20% bật',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(v_msg, 160), 'dat', false
      ));
    end if;
  end;

  -- ===================================================================================================
  -- 9. PROMO_CHECK & REALPHONE_PROMO_CHECK VỚI MÃ TẠM 10% MỌI SCOPE (GIẢM 20% ĐANG BẬT)
  -- ===================================================================================================
  begin
    update public.settings
       set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
         'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
         'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
         'qty_disc', '{}'::jsonb
       )
     where id = 1;

    insert into public.promo_codes(code, kind, note, d_percent, d_max, d_min_order, scopes, max_uses, per_user, expires_at, active)
    values (
      v_code, 'discount', 'Kiểm thử v128', 10, null, 0,
      array['cp_new', 'cp_renew', 'cp_upgrade', 'vps_new', 'vps_renew', 'product'],
      100, 10, now() + interval '1 day', true
    );
  exception when others then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'Tạo mã khuyến mãi tạm 10%', 'mong', 'tạo thành công',
      'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
    ));
  end;

  -- 9a. promo_check(cp_renew) khớp cloudphone_renew khi dùng mã tạm 10%
  if v_cp_ok then
    begin
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = 'none', ctv_discount = 0, balance = 100000000 where id = v_cp.user_id;
      delete from public.promo_redemptions where user_id = v_cp.user_id and created_at >= now() - interval '1 day';
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_cp.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_cp.user_id::text, 'role', 'authenticated')::text, true);

      v_jr := public.promo_check(v_code, 'cp_renew', p_phone => v_cp.id, p_days => 1);
      v_exp := (v_jr->>'price')::bigint;
      select balance into v_bal0 from public.profiles where id = v_cp.user_id;
      perform public.cloudphone_renew(v_cp.id, 1, v_code, false);
      select balance into v_bal1 from public.profiles where id = v_cp.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'promo_check(cp_renew) khớp cloudphone_renew (giảm 20% + mã 10%)',
        'mong', v_exp, 'thuc', v_diff,
        'dat', coalesce((v_jr->>'ok')::boolean, false) and (v_jr->>'qty_pct')::int = 20 and v_diff = v_exp and v_diff < (v_cp_base * 80) / 100
      ));
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'promo_check(cp_renew) khớp cloudphone_renew (giảm 20% + mã 10%)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- 9b. realphone_promo_check(cp_renew) khớp realphone_renew khi dùng mã tạm 10%
  if v_rp_ok then
    begin
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = 'none', ctv_discount = 0, balance = 100000000 where id = v_rp.user_id;
      delete from public.promo_redemptions where user_id = v_rp.user_id and created_at >= now() - interval '1 day';
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_rp.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_rp.user_id::text, 'role', 'authenticated')::text, true);

      v_j := public.realphone_promo_check(v_code, p_days => 1, p_scope => 'cp_renew', p_phone => v_rp.id);
      v_exp := (v_j->>'price')::bigint;
      select balance into v_bal0 from public.profiles where id = v_rp.user_id;
      perform public.realphone_renew(v_rp.id, 1, v_code, false);
      select balance into v_bal1 from public.profiles where id = v_rp.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'realphone_promo_check(cp_renew) khớp realphone_renew (giảm 20% + mã 10%)',
        'mong', v_exp, 'thuc', v_diff,
        'dat', coalesce((v_j->>'ok')::boolean, false) and (v_j->>'qty_pct')::int = 20 and v_diff = v_exp and v_diff < (v_rp_base * 80) / 100
      ));
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'realphone_promo_check(cp_renew) khớp realphone_renew (giảm 20% + mã 10%)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- 9c. promo_check(vps_renew) khớp renew_vps khi dùng mã tạm 10%
  if v_vps_ok then
    begin
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = 'none', ctv_discount = 0, balance = 100000000 where id = v_vps.user_id;
      delete from public.promo_redemptions where user_id = v_vps.user_id and created_at >= now() - interval '1 day';
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_vps.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_vps.user_id::text, 'role', 'authenticated')::text, true);

      v_jr := public.promo_check(v_code, 'vps_renew', p_days => v_vps_d, p_machine => v_vps.id);
      v_exp := (v_jr->>'price')::bigint;
      select balance into v_bal0 from public.profiles where id = v_vps.user_id;
      perform public.renew_vps(v_vps.id, v_vps_d, v_code);
      select balance into v_bal1 from public.profiles where id = v_vps.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'promo_check(vps_renew) khớp renew_vps (giảm 20% + mã 10%)',
        'mong', v_exp, 'thuc', v_diff,
        'dat', coalesce((v_jr->>'ok')::boolean, false) and (v_jr->>'qty_pct')::int = 20 and v_diff = v_exp and v_diff < (v_vps_b * 80) / 100
      ));
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = v_vps_ctvs, ctv_discount = v_vps_ctvd where id = v_vps.user_id;
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'promo_check(vps_renew) khớp renew_vps (giảm 20% + mã 10%)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- ===================================================================================================
  -- 10. KHÁCH CTV 10% (ctv_status = 'approved', ctv_discount = 10) + GIẢM 20% BẬT
  -- ===================================================================================================
  if v_cp_ok then
    begin
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = 'approved', ctv_discount = 10, balance = 100000000 where id = v_cp.user_id;
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_cp.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_cp.user_id::text, 'role', 'authenticated')::text, true);

      v_ctv := public._ctv_price(v_cp.user_id, v_cp_base);
      v_exp := (v_ctv * 80) / 100;
      select balance into v_bal0 from public.profiles where id = v_cp.user_id;
      perform public.cloudphone_renew(v_cp.id, 1, null, false);
      select balance into v_bal1 from public.profiles where id = v_cp.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'CTV 10% + giảm 20% (cloudphone_renew)',
        'mong', v_exp, 'thuc', v_diff,
        'dat', v_ctv < v_cp_base and v_diff = v_exp
      ));

      -- Khôi phục CTV ban đầu của chủ máy ĐT đám mây trong giao dịch
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = v_cp_ctv_s, ctv_discount = v_cp_ctv_d where id = v_cp.user_id;
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'CTV 10% + giảm 20% (cloudphone_renew)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  if v_rp_ok then
    begin
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = 'approved', ctv_discount = 10, balance = 100000000 where id = v_rp.user_id;
      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', v_rp.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', v_rp.user_id::text, 'role', 'authenticated')::text, true);

      v_ctv := public._rp_ctv(v_rp.user_id, v_rp_base);
      v_exp := (v_ctv * 80) / 100;
      select balance into v_bal0 from public.profiles where id = v_rp.user_id;
      perform public.realphone_renew(v_rp.id, 1, null, false);
      select balance into v_bal1 from public.profiles where id = v_rp.user_id;
      v_diff := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'CTV 10% + giảm 20% (realphone_renew)',
        'mong', v_exp, 'thuc', v_diff,
        'dat', v_diff = v_exp
      ));

      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách trước khi đặt số dư thử
      update public.profiles set ctv_status = v_rp_ctv_s, ctv_discount = v_rp_ctv_d where id = v_rp.user_id;
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'CTV 10% + giảm 20% (realphone_renew)',
        'mong', coalesce(v_exp, 0), 'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- ===================================================================================================
  -- 11. AUTO_RENEW_TICK: tự gia hạn ĐT đám mây còn 1 giờ · chống trừ 2 lần · tắt pref máy không tồn tại
  -- ===================================================================================================
  if not v_cp_ok then
    kq := kq || jsonb_build_array(jsonb_build_object(
      'ten', 'auto_renew_tick', 'mong', 'bỏ qua',
      'thuc', 'bỏ qua: không có ĐT đám mây phù hợp', 'dat', true
    ));
  else
    begin
      -- Tắt mọi dòng prefs khác trong giao dịch để không đụng máy khác
      update public.auto_renew_prefs set enabled = false;

      -- Bật giảm 20%, đặt máy mượn hết hạn sau 1 giờ và pending_renew_days = 0
      update public.settings
         set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
           'xmas_sale', true, 'xmas_sale_pct', 20, 'xmas_sale_until', v_d_on,
           'xmas_sale_v', case when coalesce(data->>'xmas_sale_v', '') ~ '^[0-9]+$' then greatest((data->>'xmas_sale_v')::int, 91) else 91 end,
           'qty_disc', '{}'::jsonb
         )
       where id = 1;
      update public.cloud_phones
         set expires_at = now() + interval '1 hour', pending_renew_days = 0
       where id = v_cp.id;
      perform set_config('request.jwt.claim.sub', '', true); perform set_config('request.jwt.claims', '', true);   -- bỏ vai khách: lớp chống tự cộng tiền chặn / khoá nếu đặt số dư khi đang đóng vai khách
      update public.profiles set balance = 100000000 where id = v_cp.user_id;

      delete from public.auto_renew_prefs
       where user_id = v_cp.user_id and kind = 'cp'
         and target_id in (v_cp.id::text, '00000000-0000-0000-0000-000000000000');

      insert into public.auto_renew_prefs(user_id, kind, target_id, enabled, days, last_try_at, last_err)
      values
        (v_cp.user_id, 'cp', v_cp.id::text, true, 1, null, null),
        (v_cp.user_id, 'cp', '00000000-0000-0000-0000-000000000000', true, 1, null, null);

      -- Lượt 1: gia hạn thành công với giá đã giảm 20% + tắt dòng máy không tồn tại
      v_ctv := public._ctv_price(v_cp.user_id, v_cp_base);
      v_exp := (v_ctv * 80) / 100;
      select coalesce(pending_renew_days, 0) into v_pend0 from public.cloud_phones where id = v_cp.id;
      select balance into v_bal0 from public.profiles where id = v_cp.user_id;

      v_n1 := public.auto_renew_tick();

      select balance into v_bal1 from public.profiles where id = v_cp.user_id;
      select coalesce(pending_renew_days, 0) into v_pend1 from public.cloud_phones where id = v_cp.id;
      select last_err into v_ar_err from public.auto_renew_prefs
       where user_id = v_cp.user_id and kind = 'cp' and target_id = v_cp.id::text;
      select enabled into v_ar_gone from public.auto_renew_prefs
       where user_id = v_cp.user_id and kind = 'cp' and target_id = '00000000-0000-0000-0000-000000000000';
      v_diff1 := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'auto_renew_tick lượt 1: tự gia hạn giá đã giảm 20%, last_err null, pending +1',
        'mong', 'n>=1, tru=' || v_exp::text || ', pend=' || (v_pend0 + 1)::text || ', err=null',
        'thuc', 'n=' || coalesce(v_n1, -1)::text || ', tru=' || v_diff1::text || ', pend=' || v_pend1::text
                || ', err=' || coalesce(v_ar_err, 'null'),
        'dat', v_n1 >= 1 and v_ar_err is null and v_diff1 = v_exp and v_pend1 = v_pend0 + 1
      ));

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'auto_renew_tick: dòng trỏ máy không tồn tại → tự đặt enabled = false',
        'mong', 'false',
        'thuc', coalesce(v_ar_gone::text, 'null'),
        'dat', v_ar_gone is false
      ));

      -- Lượt 2 ngay sau khi xoá last_try_at → KHÔNG trừ thêm vì pending_renew_days > 0
      update public.auto_renew_prefs set last_try_at = null
       where user_id = v_cp.user_id and kind = 'cp' and target_id = v_cp.id::text;
      select balance into v_bal0 from public.profiles where id = v_cp.user_id;

      v_n2 := public.auto_renew_tick();

      select balance into v_bal1 from public.profiles where id = v_cp.user_id;
      select coalesce(pending_renew_days, 0) into v_pend2 from public.cloud_phones where id = v_cp.id;
      v_diff2 := v_bal0 - v_bal1;

      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'auto_renew_tick lượt 2 (pending > 0): KHÔNG trừ thêm tiền',
        'mong', 'n=0, tru=0, pend=' || v_pend1::text,
        'thuc', 'n=' || coalesce(v_n2, -1)::text || ', tru=' || v_diff2::text || ', pend=' || v_pend2::text,
        'dat', v_n2 = 0 and v_diff2 = 0 and v_pend2 = v_pend1
      ));
    exception when others then
      kq := kq || jsonb_build_array(jsonb_build_object(
        'ten', 'auto_renew_tick', 'mong', 'đạt',
        'thuc', 'LỖI: ' || left(sqlerrm, 160), 'dat', false
      ));
    end;
  end if;

  -- Tổng hợp kết quả và ROLLBACK toàn bộ giao dịch kiểm thử
  select coalesce(jsonb_agg(x), '[]'::jsonb)
    into fails
    from jsonb_array_elements(kq) x
   where not coalesce((x->>'dat')::boolean, false);

  -- thông báo lỗi bị cắt ở khoảng 4.000 ký tự → bản tóm tắt gọn từng ca (ten | mong | thuc), ca hỏng để đầy đủ ở 'fail'
  raise exception 'KETQUA %', jsonb_build_object(
    'ok', jsonb_array_length(fails) = 0,
    'n', jsonb_array_length(kq),
    'fail', fails,
    'dat', (select string_agg(left(x->>'ten', 62) || ' | ' || left(x->>'mong', 28) || ' | ' || left(x->>'thuc', 28), E'\n') from jsonb_array_elements(kq) x where coalesce((x->>'dat')::boolean, false))
  );
end $t$;
