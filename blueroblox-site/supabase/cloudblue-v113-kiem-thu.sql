-- =====================================================================================================
-- Kiểm thử SQL v113 (Người thử CH Play — đăng ký Gmail, báo cáo, tiến độ; CHỈ THÊM MỚI)
-- CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v113.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v113-nguoi-thu-ch-play.sql.
-- =====================================================================================================
begin;

do $test_v113$
declare
  v_rls      boolean;
  v_pol_cnt  int;
  v_priv_cnt int;
  v_fn_cnt   int;
  v_ver      text;
  v_err      text;
  v_u1       uuid;
  v_u2       uuid;
  v_adm      uuid;
  v_base     int := 0;
  v_res      jsonb;
  v_lst      jsonb;
  v_cfg      jsonb;
  v_prog     jsonb;
  v_tid      bigint;
  v_rid      bigint;
  v_item     jsonb;
begin
  -- 1. Kiểm 2 bảng tồn tại, bật RLS, 0 policy, anon / authenticated không có quyền bảng; đủ hàm security definer & phân quyền
  if to_regclass('public.play_testers') is null then
    raise exception 'v113: thieu bang public.play_testers';
  end if;
  if to_regclass('public.play_tester_reports') is null then
    raise exception 'v113: thieu bang public.play_tester_reports';
  end if;

  select relrowsecurity into v_rls from pg_class where oid = 'public.play_testers'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v113: play_testers phai bat RLS';
  end if;
  select relrowsecurity into v_rls from pg_class where oid = 'public.play_tester_reports'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v113: play_tester_reports phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies
   where schemaname = 'public' and tablename in ('play_testers', 'play_tester_reports');
  if v_pol_cnt <> 0 then
    raise exception 'v113: 2 bang play_testers / play_tester_reports phai KHONG co policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name in ('play_testers', 'play_tester_reports')
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v113: 2 bang con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  select count(*) into v_fn_cnt
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname in (
       '_play_tester_cfg', '_play_tester_progress', '_play_tester_gift',
       'play_tester_me', 'play_tester_join', 'play_tester_joined', 'play_tester_report',
       'admin_play_tester_list', 'admin_play_tester_set', 'admin_play_tester_report_set', 'admin_play_tester_cfg'
     )
     and p.prosecdef = true;
  if v_fn_cnt < 11 then
    raise exception 'v113: thieu ham security definer (chi thay %/11)', v_fn_cnt;
  end if;

  if not has_function_privilege('anon', 'public.play_tester_me()', 'execute') then
    raise exception 'v113: anon phai goi duoc play_tester_me()';
  end if;

  if has_function_privilege('anon', 'public.play_tester_join(text)', 'execute')
     or has_function_privilege('anon', 'public.play_tester_joined()', 'execute')
     or has_function_privilege('anon', 'public.play_tester_report(text, text)', 'execute')
     or has_function_privilege('anon', 'public.admin_play_tester_list()', 'execute')
     or has_function_privilege('anon', 'public.admin_play_tester_set(bigint, text)', 'execute')
     or has_function_privilege('anon', 'public.admin_play_tester_report_set(bigint, text, text)', 'execute')
     or has_function_privilege('anon', 'public.admin_play_tester_cfg(jsonb)', 'execute')
     or has_function_privilege('anon', 'public._play_tester_cfg()', 'execute')
     or has_function_privilege('anon', 'public._play_tester_progress()', 'execute')
     or has_function_privilege('anon', 'public._play_tester_gift()', 'execute') then
    raise exception 'v113: anon KHONG duoc goi join / joined / report / admin_* / _play_tester_*';
  end if;

  if not has_function_privilege('authenticated', 'public.play_tester_me()', 'execute')
     or not has_function_privilege('authenticated', 'public.play_tester_join(text)', 'execute')
     or not has_function_privilege('authenticated', 'public.play_tester_joined()', 'execute')
     or not has_function_privilege('authenticated', 'public.play_tester_report(text, text)', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_play_tester_list()', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_play_tester_set(bigint, text)', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_play_tester_report_set(bigint, text, text)', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_play_tester_cfg(jsonb)', 'execute') then
    raise exception 'v113: authenticated phai goi duoc play_tester_* va admin_play_tester_*';
  end if;

  if has_function_privilege('authenticated', 'public._play_tester_cfg()', 'execute')
     or has_function_privilege('authenticated', 'public._play_tester_progress()', 'execute')
     or has_function_privilege('authenticated', 'public._play_tester_gift()', 'execute') then
    raise exception 'v113: authenticated KHONG duoc goi _play_tester_*';
  end if;

  select coalesce(data->>'play_tester_v', '') into v_ver from public.settings where id = 1;
  if v_ver <> '113' then
    raise exception 'v113: settings.data.play_tester_v phai = 113, nhan: %', v_ver;
  end if;

  -- Lấy 2 người KHÔNG phải admin, không khoá và 1 admin không khoá
  select id into v_u1
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
   order by id
   limit 1;

  select id into v_u2
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
     and id <> v_u1
   order by id
   limit 1;

  select id into v_adm
    from public.profiles
   where role = 'admin' and not coalesce(locked, false)
   order by id
   limit 1;

  if v_u1 is null or v_u2 is null then
    raise exception 'v113: can it nhat 2 tai khoan thuong (khong khoa) trong profiles de kiem thu';
  end if;
  if v_adm is null then
    raise exception 'v113: can it nhat 1 tai khoan admin (khong khoa) trong profiles de kiem thu';
  end if;

  -- Dọn dữ liệu thử trong giao dịch (role mặc định) và đặt cấu hình {on:true, cap:100}
  delete from public.play_tester_reports where user_id in (v_u1, v_u2);
  delete from public.play_testers
   where user_id in (v_u1, v_u2)
      or lower(gmail) like 'kt-v113-%@example.com';

  select count(*)::int into v_base from public.play_testers where status <> 'removed';

  update public.settings
     set data = jsonb_set(
       coalesce(data, '{}'::jsonb),
       '{play_tester}',
       jsonb_build_object('on', true, 'cap', greatest(100, least(2000, v_base + 10))),
       true
     )
   where id = 1;

  -- 2. Giả lập anon (không sub)
  set local role anon;
  perform set_config('request.jwt.claim.sub', '', true);
  perform set_config('request.jwt.claims', '{}', true);

  v_res := public.play_tester_me();
  if coalesce((v_res->>'v')::int, 0) <> 113
     or jsonb_typeof(v_res->'me') <> 'null'
     or (v_res->'reports') <> '[]'::jsonb
     or coalesce(v_res->'progress'->>'stage', '') = '' then
    raise exception 'v113 (ca 2): anon play_tester_me() sai: %', v_res;
  end if;
  reset role;

  -- 3. Người 1: me null -> join sai -> join hợp lệ -> join lại -> đổi ngay (PT_SLOW) -> joined (PT_NOT_ADDED) -> report sai/đúng
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_res := public.play_tester_me();
  if jsonb_typeof(v_res->'me') <> 'null' then
    raise exception 'v113 (ca 3): nguoi 1 luc dau me phai la null, nhan: %', v_res->'me';
  end if;

  v_err := '';
  begin
    perform public.play_tester_join('abc');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD_EMAIL' in v_err) = 0 then
    raise exception 'v113 (ca 3): join abc phai bao PT_BAD_EMAIL, nhan: %', v_err;
  end if;

  v_res := public.play_tester_join(' KT-V113-A@Example.com ');
  if coalesce(v_res->'me'->>'status', '') <> 'pending'
     or coalesce(v_res->'me'->>'gmail', '') <> 'kt-v113-a@example.com' then
    raise exception 'v113 (ca 3): join hop le sai ket qua: %', v_res->'me';
  end if;

  -- Join lại cùng gmail -> không lỗi
  v_res := public.play_tester_join('kt-v113-a@example.com');
  if coalesce(v_res->'me'->>'status', '') <> 'pending' then
    raise exception 'v113 (ca 3): join lai cung gmail khong duoc doi trang thai: %', v_res->'me';
  end if;

  -- Đổi ngay sang gmail khác -> PT_SLOW
  v_err := '';
  begin
    perform public.play_tester_join('kt-v113-b@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_SLOW' in v_err) = 0 then
    raise exception 'v113 (ca 3): doi gmail ngay phai bao PT_SLOW, nhan: %', v_err;
  end if;

  -- play_tester_joined() khi đang pending -> PT_NOT_ADDED
  v_err := '';
  begin
    perform public.play_tester_joined();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_NOT_ADDED' in v_err) = 0 then
    raise exception 'v113 (ca 3): joined khi pending phai bao PT_NOT_ADDED, nhan: %', v_err;
  end if;

  -- Report kind 'x' -> PT_BAD
  v_err := '';
  begin
    perform public.play_tester_report('x', 'Noi dung hop le');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v113 (ca 3): report kind x phai bao PT_BAD, nhan: %', v_err;
  end if;

  -- Report body 'ab' -> PT_BAD
  v_err := '';
  begin
    perform public.play_tester_report('bug', 'ab');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v113 (ca 3): report body ab phai bao PT_BAD, nhan: %', v_err;
  end if;

  -- Report hợp lệ -> 1 báo cáo
  v_res := public.play_tester_report('bug', 'Bao cao kiem thu v113');
  if jsonb_array_length(v_res->'reports') <> 1 then
    raise exception 'v113 (ca 3): sau report hop le phai co 1 bao cao, nhan: %', v_res->'reports';
  end if;
  reset role;

  -- 4. Người 2: trùng gmail -> PT_EMAIL_TAKEN; joined -> PT_NONE; report -> PT_NONE; không lộ gmail người 1
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.play_tester_join('kt-v113-a@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_EMAIL_TAKEN' in v_err) = 0 then
    raise exception 'v113 (ca 4): join gmail nguoi 1 phai bao PT_EMAIL_TAKEN, nhan: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.play_tester_joined();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_NONE' in v_err) = 0 then
    raise exception 'v113 (ca 4): nguoi 2 chua dang ky goi joined phai bao PT_NONE, nhan: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.play_tester_report('idea', 'Gop y thu nghiem');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_NONE' in v_err) = 0 then
    raise exception 'v113 (ca 4): nguoi 2 chua dang ky goi report phai bao PT_NONE, nhan: %', v_err;
  end if;

  v_res := public.play_tester_me();
  if position('kt-v113-a' in lower(v_res::text)) > 0 then
    raise exception 'v113 (ca 4): play_tester_me() cua nguoi 2 lo gmail nguoi 1: %', v_res;
  end if;
  reset role;

  -- 5. Người 1 gọi admin_play_tester_list() -> FORBIDDEN
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.admin_play_tester_list();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('FORBIDDEN' in v_err) = 0 then
    raise exception 'v113 (ca 5): nguoi thuong goi admin_play_tester_list() phai bao FORBIDDEN, nhan: %', v_err;
  end if;
  reset role;

  -- 6. Admin (aal2): list, set added, set zzz -> PT_BAD, report_set, cfg cap 0 -> PT_BAD, cfg on false
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_lst := public.admin_play_tester_list();
  if coalesce((v_lst->>'v')::int, 0) <> 113
     or coalesce((v_lst->'counts'->>'pending')::int, 0) < 1 then
    raise exception 'v113 (ca 6): admin_play_tester_list() sai cau truc/dem: %', v_lst;
  end if;

  select (elem->>'id')::bigint into v_tid
    from jsonb_array_elements(v_lst->'rows') elem
   where elem->>'gmail' = 'kt-v113-a@example.com'
   limit 1;
  if v_tid is null then
    raise exception 'v113 (ca 6): khong thay kt-v113-a@example.com trong rows';
  end if;

  select (elem->>'id')::bigint into v_rid
    from jsonb_array_elements(v_lst->'reports') elem
   where elem->>'gmail' = 'kt-v113-a@example.com'
     and elem->>'body' = 'Bao cao kiem thu v113'
   limit 1;
  if v_rid is null then
    raise exception 'v113 (ca 6): khong thay bao cao cua nguoi 1 trong reports';
  end if;

  v_lst := public.admin_play_tester_set(v_tid, 'added');
  select elem into v_item
    from jsonb_array_elements(v_lst->'rows') elem
   where (elem->>'id')::bigint = v_tid
   limit 1;
  if coalesce(v_item->>'status', '') <> 'added'
     or jsonb_typeof(v_item->'added_at') = 'null' then
    raise exception 'v113 (ca 6): admin_play_tester_set(added) sai: %', v_item;
  end if;

  v_err := '';
  begin
    perform public.admin_play_tester_set(v_tid, 'zzz');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v113 (ca 6): admin_play_tester_set(zzz) phai bao PT_BAD, nhan: %', v_err;
  end if;

  v_lst := public.admin_play_tester_report_set(v_rid, 'seen', 'Shop đã nhận');
  select elem into v_item
    from jsonb_array_elements(v_lst->'reports') elem
   where (elem->>'id')::bigint = v_rid
   limit 1;
  if coalesce(v_item->>'status', '') <> 'seen'
     or coalesce(v_item->>'reply', '') <> 'Shop đã nhận' then
    raise exception 'v113 (ca 6): admin_play_tester_report_set sai: %', v_item;
  end if;

  v_err := '';
  begin
    perform public.admin_play_tester_cfg('{"cap": 0}'::jsonb);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v113 (ca 6): admin_play_tester_cfg(cap=0) phai bao PT_BAD, nhan: %', v_err;
  end if;

  v_cfg := public.admin_play_tester_cfg('{"on": false}'::jsonb);
  if coalesce((v_cfg->>'on')::boolean, true) is not false then
    raise exception 'v113 (ca 6): admin_play_tester_cfg(on=false) sai: %', v_cfg;
  end if;
  reset role;

  -- 7. Người 1: play_tester_joined() -> status = joined, joined_at != null, thấy reply
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_res := public.play_tester_joined();
  if coalesce(v_res->'me'->>'status', '') <> 'joined'
     or jsonb_typeof(v_res->'me'->'joined_at') = 'null'
     or coalesce(v_res->'reports'->0->>'reply', '') <> 'Shop đã nhận' then
    raise exception 'v113 (ca 7): nguoi 1 joined/reply sai: %', v_res;
  end if;
  reset role;

  -- 8. Người 2 khi cấu hình tắt -> PT_OFF; Admin bật lại + cap: 1 -> Người 2 join -> PT_FULL
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.play_tester_join('kt-v113-c@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_OFF' in v_err) = 0 then
    raise exception 'v113 (ca 8): khi cau hinh tat phai bao PT_OFF, nhan: %', v_err;
  end if;
  reset role;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  perform public.admin_play_tester_cfg('{"on": true, "cap": 1}'::jsonb);
  reset role;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.play_tester_join('kt-v113-c@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_FULL' in v_err) = 0 then
    raise exception 'v113 (ca 8): khi day cap phai bao PT_FULL, nhan: %', v_err;
  end if;
  reset role;

  -- 8b. Gmail đã bị « Bỏ » → gửi lại đúng Gmail đó báo PT_REMOVED; gửi Gmail khác → quay lại « Chờ thêm »
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  perform public.admin_play_tester_cfg('{"on": true, "cap": 2000}'::jsonb);
  perform public.admin_play_tester_set(v_tid, 'removed');
  reset role;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);
  v_err := '';
  begin
    perform public.play_tester_join('kt-v113-a@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_REMOVED' in v_err) = 0 then
    raise exception 'v113 (ca 8b): gui lai Gmail da bi bo phai bao PT_REMOVED, nhan: %', v_err;
  end if;
  v_res := public.play_tester_join('kt-v113-d@example.com');
  if coalesce(v_res->'me'->>'status', '') <> 'pending' or coalesce(v_res->'me'->>'gmail', '') <> 'kt-v113-d@example.com' then
    raise exception 'v113 (ca 8b): doi Gmail sau khi bi bo sai: %', v_res;
  end if;
  reset role;

  -- 9. Kiểm _play_tester_progress() với play_track.data giả (role mặc định)
  if to_regclass('public.play_track') is not null then
    insert into public.play_track(id, data, updated_at)
    values (1, '{"testers":{"opted":"12","need":12},"days":{"n":3,"need":14,"since":"2026-12-26","done":false}}'::jsonb, now())
    on conflict (id) do update set data = excluded.data, updated_at = excluded.updated_at;

    v_prog := public._play_tester_progress();
    if coalesce(v_prog->>'stage', '') <> 'counting'
       or coalesce(v_prog->>'since', '') <> '2026-12-26'
       or coalesce((v_prog->>'opted')::int, -1) <> 12
       or coalesce((v_prog->>'days_n')::int, -1) <> 3 then
      raise exception 'v113 (ca 9a): progress counting sai: %', v_prog;
    end if;

    update public.play_track set data = '{"testers":{"opted":"rác"}}'::jsonb where id = 1;
    v_prog := public._play_tester_progress();
    if coalesce((v_prog->>'opted')::int, -1) <> 0
       or coalesce(v_prog->>'stage', '') <> 'need_testers' then
      raise exception 'v113 (ca 9b): progress rac sai: %', v_prog;
    end if;

    update public.play_track set data = '{"store":{"live":true}}'::jsonb where id = 1;
    v_prog := public._play_tester_progress();
    if coalesce(v_prog->>'stage', '') <> 'live'
       or coalesce((v_prog->>'store_live')::boolean, false) is not true then
      raise exception 'v113 (ca 9c): progress live sai: %', v_prog;
    end if;

    update public.play_track set data = '{"prod_access":{"state":"applied"}}'::jsonb where id = 1;
    v_prog := public._play_tester_progress();
    if coalesce(v_prog->>'stage', '') <> 'prod_review'
       or coalesce(v_prog->>'prod_state', '') <> 'applied' then
      raise exception 'v113 (ca 9d): progress prod_review sai: %', v_prog;
    end if;
  else
    raise exception 'v113 (ca 9): thieu bang public.play_track de kiem _play_tester_progress()';
  end if;

  reset role;
  raise notice 'v113 kiem thu: TAT CA CAC CA DEU DAT!';
end $test_v113$;

rollback;
