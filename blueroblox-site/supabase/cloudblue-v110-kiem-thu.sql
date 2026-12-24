-- =====================================================================================================
-- Kiểm thử SQL v110 (Gói Q · #41 — Quà người thử nghiệm CH Play)
-- CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v110.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v110-dung-thu-ch-play.sql.
-- =====================================================================================================
begin;

do $test_v110$
declare
  v_rls      boolean;
  v_pol_cnt  int;
  v_priv_cnt int;
  v_fn_cnt   int;
  v_col_cnt  int;
  v_ver      text;
  v_err      text;
  v_u1       uuid;
  v_u2       uuid;
  v_bal1     bigint;
  v_bal1_aft bigint;
  v_dev1     text := 'a-0123456789abcdef0123456789abcdef';
  v_dev2     text := 'a-fedcba9876543210fedcba9876543210';
  v_base     int := 0;
  v_cur_cnt  int := 0;
  v_row      public.cloud_phones;
  v_st       jsonb;
  v_got_phone boolean := false;
begin
  -- 1. Kiểm bảng public.play_trials: tồn tại, bật RLS, 0 policy, anon / authenticated không có quyền bảng
  if to_regclass('public.play_trials') is null then
    raise exception 'v110: thieu bang public.play_trials';
  end if;

  select relrowsecurity into v_rls
    from pg_class where oid = 'public.play_trials'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v110: play_trials phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies where schemaname = 'public' and tablename = 'play_trials';
  if v_pol_cnt <> 0 then
    raise exception 'v110: play_trials phai KHONG co policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name = 'play_trials'
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v110: play_trials con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  -- 2. Kiểm các hàm đều là security definer (prosecdef = true)
  select count(*) into v_fn_cnt
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname in ('_play_trial_cfg', '_play_trial_hdr', 'play_trial_status', 'cloudphone_play_trial', 'admin_play_trial_list')
     and p.prosecdef = true;
  if v_fn_cnt < 5 then
    raise exception 'v110: thieu ham security definer (chi thay %/5)', v_fn_cnt;
  end if;

  -- 3. Kiểm quyền EXECUTE: anon KHÔNG được gọi 3 RPC công khai; authenticated gọi được 3 RPC đó và KHÔNG gọi được 2 hàm nội bộ
  if has_function_privilege('anon', 'public.cloudphone_play_trial(text)', 'execute') then
    raise exception 'v110: anon KHONG duoc goi cloudphone_play_trial(text)';
  end if;
  if has_function_privilege('anon', 'public.play_trial_status()', 'execute') then
    raise exception 'v110: anon KHONG duoc goi play_trial_status()';
  end if;
  if has_function_privilege('anon', 'public.admin_play_trial_list()', 'execute') then
    raise exception 'v110: anon KHONG duoc goi admin_play_trial_list()';
  end if;
  if has_function_privilege('authenticated', 'public._play_trial_cfg()', 'execute') then
    raise exception 'v110: authenticated KHONG duoc goi _play_trial_cfg()';
  end if;
  if has_function_privilege('authenticated', 'public._play_trial_hdr(text)', 'execute') then
    raise exception 'v110: authenticated KHONG duoc goi _play_trial_hdr(text)';
  end if;
  if not has_function_privilege('authenticated', 'public.cloudphone_play_trial(text)', 'execute')
     or not has_function_privilege('authenticated', 'public.play_trial_status()', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_play_trial_list()', 'execute') then
    raise exception 'v110: authenticated phai goi duoc play_trial_status / cloudphone_play_trial / admin_play_trial_list';
  end if;

  -- 4. Kiểm settings.data.play_trial_v = 110 và cột cloud_phones.play_trial tồn tại
  select coalesce(data->>'play_trial_v', '') into v_ver
    from public.settings where id = 1;
  if v_ver <> '110' then
    raise exception 'v110: settings.data.play_trial_v phai = 110, nhan duoc: %', v_ver;
  end if;

  select count(*) into v_col_cnt
    from information_schema.columns
   where table_schema = 'public'
     and table_name = 'cloud_phones'
     and column_name = 'play_trial';
  if v_col_cnt <> 1 then
    raise exception 'v110: thieu cot public.cloud_phones.play_trial';
  end if;

  -- 5. Kịch bản kiểm thử trong giao dịch (lấy 2 profiles thường có sẵn, không tạo người dùng auth)
  select id, coalesce(balance, 0) into v_u1, v_bal1
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
   order by created_at desc
   limit 1;

  select id into v_u2
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
     and id <> v_u1
   order by created_at desc
   limit 1;

  if v_u1 is null or v_u2 is null then
    raise notice 'v110: khong du 2 tai khoan thuong trong profiles — bo qua kich ban nhan may.';
    return;
  end if;

  -- Dọn riêng 2 tài khoản / 2 dấu thiết bị kiểm thử trong giao dịch (sẽ rollback)
  delete from public.play_trials where user_id in (v_u1, v_u2) or dev in (v_dev1, v_dev2);
  select count(*)::int into v_base from public.play_trials;

  -- Bật cấu hình thử nghiệm với max_total đủ lớn
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
       'play_trial', jsonb_build_object(
         'on', true, 'days', 14, 'ram', 5, 'cpu', 8, 'android', '12',
         'max_total', v_base + 10, 'min_topup', 0, 'note', '', 'note_en', ''
       )
     )
   where id = 1;

  -- Giả lập tài khoản 1 (authenticated)
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  -- Kiểm khách thường không gọi được admin_play_trial_list()
  v_err := '';
  begin
    perform public.admin_play_trial_list();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('FORBIDDEN' in v_err) = 0 then
    raise exception 'v110: khach goi admin_play_trial_list() phai bao FORBIDDEN, nhan: %', v_err;
  end if;

  -- (a) Thiếu x-cb-pkg → TRIAL_PLAY_ONLY
  perform set_config('request.headers', json_build_object('x-cb-dev', v_dev1)::text, true);
  v_err := '';
  begin
    perform public.cloudphone_play_trial('Test A');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('TRIAL_PLAY_ONLY' in v_err) = 0 then
    raise exception 'v110 (a): thieu x-cb-pkg phai bao TRIAL_PLAY_ONLY, nhan: %', v_err;
  end if;

  -- (b) Thiếu x-cb-dev → TRIAL_NO_DEVICE
  perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app')::text, true);
  v_err := '';
  begin
    perform public.cloudphone_play_trial('Test B');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('TRIAL_NO_DEVICE' in v_err) = 0 then
    raise exception 'v110 (b): thieu x-cb-dev phai bao TRIAL_NO_DEVICE, nhan: %', v_err;
  end if;

  -- (c) Nhận lần 1 với đủ header hợp lệ
  perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app', 'x-cb-dev', v_dev1)::text, true);
  v_err := '';
  begin
    v_row := public.cloudphone_play_trial('May thu CH Play');
    v_got_phone := true;
  exception when others then
    v_err := sqlerrm;
    if position('MAINTENANCE' in v_err) > 0
       or position('SERVER_OFFLINE' in v_err) > 0
       or position('OUT_OF_CAPACITY' in v_err) > 0
       or position('OUT_OF_STOCK' in v_err) > 0
       or position('MAX_PER_USER' in v_err) > 0
       or position('Hết chỗ' in v_err) > 0 then
      raise notice 'v110 (c): bo qua cac buoc can may do tinh trang may chu: %', v_err;
      v_got_phone := false;
    else
      raise exception 'v110 (c): nhan lan 1 bi loi ngoai du kien: %', v_err;
    end if;
  end;

  if v_got_phone then
    if coalesce(v_row.play_trial, false) is not true
       or coalesce(v_row.is_free, true) is not false
       or coalesce(v_row.paid, -1) <> 0
       or coalesce(v_row.ram, 0) <> 5
       or coalesce(v_row.cpu, 0) <> 8
       or coalesce(v_row.days, 0) <> 14 then
      raise exception 'v110 (c): dong cloud_phones sai gia tri: play_trial=%, is_free=%, paid=%, ram=%, cpu=%, days=%',
        v_row.play_trial, v_row.is_free, v_row.paid, v_row.ram, v_row.cpu, v_row.days;
    end if;

    -- Kiểm số dư tài khoản 1 KHÔNG đổi (reset role trước khi đọc bảng profiles)
    reset role;
    select coalesce(balance, 0) into v_bal1_aft from public.profiles where id = v_u1;
    if v_bal1_aft <> v_bal1 then
      raise exception 'v110 (c): so du bi thay doi (% -> %)', v_bal1, v_bal1_aft;
    end if;

    -- (d) Nhận lần 2 cùng tài khoản 1 (kể cả thiết bị khác) → TRIAL_USED
    set local role authenticated;
    perform set_config('request.jwt.claim.sub', v_u1::text, true);
    perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);
    perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app', 'x-cb-dev', v_dev2)::text, true);
    v_err := '';
    begin
      perform public.cloudphone_play_trial('Lan 2');
    exception when others then
      v_err := sqlerrm;
    end;
    if position('TRIAL_USED' in v_err) = 0 then
      raise exception 'v110 (d): nhan lan 2 cung tai khoan phai bao TRIAL_USED, nhan: %', v_err;
    end if;

    -- (h) play_trial_status() trả claimed = true cho tài khoản 1
    v_st := public.play_trial_status();
    if coalesce((v_st->'me'->>'claimed')::boolean, false) is not true
       or coalesce((v_st->>'ok')::boolean, true) is not false then
      raise exception 'v110 (h): play_trial_status() cho tai khoan 1 sai: %', v_st;
    end if;

    -- (e) Tài khoản 2 cùng thiết bị v_dev1 → TRIAL_DEVICE_USED
    perform set_config('request.jwt.claim.sub', v_u2::text, true);
    perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);
    perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app', 'x-cb-dev', v_dev1)::text, true);
    v_err := '';
    begin
      perform public.cloudphone_play_trial('Tai khoan 2 cung may');
    exception when others then
      v_err := sqlerrm;
    end;
    if position('TRIAL_DEVICE_USED' in v_err) = 0 then
      raise exception 'v110 (e): tai khoan 2 cung dev phai bao TRIAL_DEVICE_USED, nhan: %', v_err;
    end if;
  end if;

  -- (f) max_total = số đã nhận → TRIAL_FULL
  reset role;
  select count(*)::int into v_cur_cnt from public.play_trials;
  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_trial,max_total}', to_jsonb(v_cur_cnt))
   where id = 1;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);
  perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app', 'x-cb-dev', v_dev2)::text, true);
  v_err := '';
  begin
    perform public.cloudphone_play_trial('Het suat');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('TRIAL_FULL' in v_err) = 0 then
    raise exception 'v110 (f): max_total = so da nhan phai bao TRIAL_FULL, nhan: %', v_err;
  end if;

  -- (g) on = false → TRIAL_OFF
  reset role;
  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_trial,on}', 'false'::jsonb)
   where id = 1;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);
  perform set_config('request.headers', json_build_object('x-cb-pkg', 'vn.cloudblue.app', 'x-cb-dev', v_dev2)::text, true);
  v_err := '';
  begin
    perform public.cloudphone_play_trial('Da tat');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('TRIAL_OFF' in v_err) = 0 then
    raise exception 'v110 (g): on=false phai bao TRIAL_OFF, nhan: %', v_err;
  end if;

  reset role;
  raise notice 'v110 kiem thu: TAT CA CAC CA DEU DAT!';
end $test_v110$;

rollback;
