-- =====================================================================================================
-- Kiểm thử SQL v114 (Duyệt người thử CH Play #48 + Máy theo dõi đa máy #49)
-- CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v114.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v114-duyet-nguoi-thu.sql.
-- =====================================================================================================
begin;

do $test_v114$
declare
  v_rls      boolean;
  v_pol_cnt  int;
  v_priv_cnt int;
  v_fn_cnt   int;
  v_ver      text;
  v_err      text;
  v_u1       uuid;
  v_u2       uuid;
  v_u3       uuid;
  v_adm      uuid;
  v_res      jsonb;
  v_lst      jsonb;
  v_cfg      jsonb;
  v_tid      bigint;
  v_tid2     bigint;
  v_idx_rev  int;
  v_idx_add  int;
  v_item     jsonb;
  v_b1       boolean;
  v_b2       boolean;
  v_big_ids  bigint[];
  v_bad_cfgs jsonb[] := array[
    '{"min_topup": -1}'::jsonb,
    '{"min_topup": "abc"}'::jsonb,
    '{"min_topup": 20000000}'::jsonb,
    '{"min_topup": 1.5}'::jsonb,
    '{"approve": "x"}'::jsonb,
    '{"runner": "BAD!"}'::jsonb,
    '{"handover_after": 51}'::jsonb
  ];
  v_bad_one  jsonb;
begin
  -- 1. Kiểm cấu trúc bảng, RLS, 0 policy, phân quyền bảng và hàm security definer
  if to_regclass('public.play_track_hosts') is null then
    raise exception 'v114 (ca 1): thieu bang public.play_track_hosts';
  end if;
  if to_regclass('public.play_track_notes') is null then
    raise exception 'v114 (ca 1): thieu bang public.play_track_notes';
  end if;

  select relrowsecurity into v_rls from pg_class where oid = 'public.play_track_hosts'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v114 (ca 1): play_track_hosts phai bat RLS';
  end if;
  select relrowsecurity into v_rls from pg_class where oid = 'public.play_track_notes'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v114 (ca 1): play_track_notes phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies
   where schemaname = 'public' and tablename in ('play_track_hosts', 'play_track_notes');
  if v_pol_cnt <> 0 then
    raise exception 'v114 (ca 1): play_track_hosts / play_track_notes phai co 0 policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name in ('play_track_hosts', 'play_track_notes')
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v114 (ca 1): play_track_hosts / play_track_notes con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  select count(*) into v_fn_cnt
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname in (
       '_play_tester_topup', '_play_tester_cfg', 'play_tester_me', 'play_tester_join',
       'admin_play_tester_list', 'admin_play_tester_approve', 'admin_play_tester_set',
       'admin_play_tester_cfg', 'play_track_note_once', 'play_track_runner_set'
     )
     and p.prosecdef = true;
  if v_fn_cnt < 10 then
    raise exception 'v114 (ca 1): thieu ham security definer (chi thay %/10)', v_fn_cnt;
  end if;

  if not has_function_privilege('anon', 'public.play_tester_me()', 'execute') then
    raise exception 'v114 (ca 1): anon phai goi duoc play_tester_me()';
  end if;

  if has_function_privilege('anon', 'public._play_tester_topup(uuid)', 'execute')
     or has_function_privilege('anon', 'public._play_tester_cfg()', 'execute')
     or has_function_privilege('anon', 'public.play_tester_join(text)', 'execute')
     or has_function_privilege('anon', 'public.admin_play_tester_approve(bigint[])', 'execute')
     or has_function_privilege('anon', 'public.play_track_note_once(text)', 'execute')
     or has_function_privilege('anon', 'public.play_track_runner_set(text, text, text)', 'execute') then
    raise exception 'v114 (ca 1): anon KHONG duoc goi _play_tester_topup / approve / play_track_*';
  end if;

  if has_function_privilege('authenticated', 'public._play_tester_topup(uuid)', 'execute')
     or has_function_privilege('authenticated', 'public._play_tester_cfg()', 'execute')
     or has_function_privilege('authenticated', 'public.play_track_note_once(text)', 'execute')
     or has_function_privilege('authenticated', 'public.play_track_runner_set(text, text, text)', 'execute') then
    raise exception 'v114 (ca 1): authenticated KHONG duoc goi _play_tester_topup / _play_tester_cfg / play_track_*';
  end if;

  if not has_function_privilege('authenticated', 'public.admin_play_tester_approve(bigint[])', 'execute') then
    raise exception 'v114 (ca 1): authenticated phai goi duoc admin_play_tester_approve(bigint[])';
  end if;

  -- 2. Kiểm settings mặc định + play_tester_v = 114
  select coalesce(data->>'play_tester_v', '') into v_ver from public.settings where id = 1;
  if v_ver <> '114' then
    raise exception 'v114 (ca 2): settings.data.play_tester_v phai = 114, nhan: %', v_ver;
  end if;

  v_cfg := public._play_tester_cfg();
  if not (v_cfg ? 'approve' and v_cfg ? 'min_topup' and v_cfg ? 'runner'
          and v_cfg ? 'next_runner' and v_cfg ? 'handover_after') then
    raise exception 'v114 (ca 2): _play_tester_cfg() thieu khoa moi: %', v_cfg;
  end if;

  -- Lấy 3 người thường (ưu tiên người ít topup) và 1 admin
  select id into v_u1
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
   order by public._play_tester_topup(id), id
   limit 1;

  select id into v_u2
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
     and id <> v_u1
   order by public._play_tester_topup(id), id
   limit 1;

  select id into v_u3
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
     and id not in (v_u1, v_u2)
   order by public._play_tester_topup(id), id
   limit 1;

  select id into v_adm
    from public.profiles
   where role = 'admin' and not coalesce(locked, false)
   order by id
   limit 1;

  if v_u1 is null or v_u2 is null or v_u3 is null then
    raise exception 'v114: can it nhat 3 tai khoan thuong (khong khoa) trong profiles';
  end if;
  if v_adm is null then
    raise exception 'v114: can it nhat 1 tai khoan admin (khong khoa) trong profiles';
  end if;

  -- Chuẩn bị môi trường sạch trong giao dịch
  delete from public.play_tester_reports where user_id in (v_u1, v_u2, v_u3);
  delete from public.play_testers
   where user_id in (v_u1, v_u2, v_u3)
      or lower(gmail) like 'kt-v114-%@example.com';
  update public.topups set status = 'pending' where user_id in (v_u1, v_u2, v_u3) and status = 'done';

  update public.settings
     set data = jsonb_set(
       coalesce(data, '{}'::jsonb),
       '{play_tester}',
       jsonb_build_object(
         'on', true,
         'cap', 2000,
         'approve', true,
         'min_topup', 100000,
         'runner', null,
         'next_runner', null,
         'handover_after', 3
       ),
       true
     )
   where id = 1;

  -- 3. User A chưa nạp & chỉ có done 60000 + pending 100000 -> PT_LOW_TOPUP
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.play_tester_join('kt-v114-a@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_LOW_TOPUP' in v_err) = 0 then
    raise exception 'v114 (ca 3a): user chua nap phai bao PT_LOW_TOPUP, nhan: %', v_err;
  end if;
  reset role;

  insert into public.topups(user_id, memo, amount, status, done_at)
  values
    (v_u1, 'KTV114A1_' || left(replace(v_u1::text, '-', ''), 8), 60000, 'done', now()),
    (v_u1, 'KTV114A2_' || left(replace(v_u1::text, '-', ''), 8), 100000, 'pending', null);

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.play_tester_join('kt-v114-a@example.com');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_LOW_TOPUP' in v_err) = 0 then
    raise exception 'v114 (ca 3b): done 60k + pending 100k van phai bao PT_LOW_TOPUP, nhan: %', v_err;
  end if;
  reset role;

  -- 4. Thêm done 50000 (tổng 110000) -> join OK -> status = 'review', play_tester_me() đủ trường mới
  insert into public.topups(user_id, memo, amount, status, done_at)
  values (v_u1, 'KTV114A3_' || left(replace(v_u1::text, '-', ''), 8), 50000, 'done', now());

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_res := public.play_tester_join('kt-v114-a@example.com');
  if coalesce((v_res->>'v')::int, 0) <> 114
     or coalesce(v_res->'me'->>'status', '') <> 'review'
     or coalesce((v_res->>'my_topup')::bigint, -1) <> 110000
     or coalesce((v_res->>'min_topup')::int, -1) <> 100000
     or coalesce((v_res->>'approve')::boolean, false) is not true then
    raise exception 'v114 (ca 4): play_tester_join / play_tester_me sai: %', v_res;
  end if;
  reset role;

  -- 5. Admin list: topup=110000, counts.review >= 1, cfg mới, hosts, added_n, dòng review đứng trước dòng added
  insert into public.play_testers(user_id, gmail, status, created_at, added_at)
  values (v_u2, 'kt-v114-added@example.com', 'added', now() + interval '1 minute', now())
  returning id into v_tid2;

  insert into public.play_track_hosts(host, label, ready, note, ver)
  values ('node-kt', 'May kiem thu', true, 'OK', '1.0')
  on conflict (host) do update set label = excluded.label, ready = excluded.ready, note = excluded.note, ver = excluded.ver;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_lst := public.admin_play_tester_list();
  if coalesce((v_lst->>'v')::int, 0) <> 114
     or coalesce((v_lst->'counts'->>'review')::int, 0) < 1
     or coalesce((v_lst->>'added_n')::int, 0) < 1
     or not (v_lst->'cfg' ? 'approve' and v_lst->'cfg' ? 'min_topup' and v_lst->'cfg' ? 'handover_after')
     or jsonb_array_length(v_lst->'hosts') < 1 then
    raise exception 'v114 (ca 5): admin_play_tester_list thieu truong/dem: %', v_lst;
  end if;

  select (elem->>'id')::bigint, elem into v_tid, v_item
    from jsonb_array_elements(v_lst->'rows') elem
   where elem->>'gmail' = 'kt-v114-a@example.com'
   limit 1;
  if v_tid is null or coalesce((v_item->>'topup')::bigint, -1) <> 110000 then
    raise exception 'v114 (ca 5): dong A khong dung topup=110000: %', v_item;
  end if;

  select idx into v_idx_rev
    from jsonb_array_elements(v_lst->'rows') with ordinality as t(elem, idx)
   where elem->>'gmail' = 'kt-v114-a@example.com'
   limit 1;
  select idx into v_idx_add
    from jsonb_array_elements(v_lst->'rows') with ordinality as t(elem, idx)
   where elem->>'gmail' = 'kt-v114-added@example.com'
   limit 1;
  if v_idx_rev is null or v_idx_add is null or v_idx_rev >= v_idx_add then
    raise exception 'v114 (ca 5): dong review (idx=%) phai dung truoc dong added (idx=%)', v_idx_rev, v_idx_add;
  end if;
  reset role;

  -- Dọn dòng added tạm của v_u2 để dùng v_u2 ở ca 8
  delete from public.play_testers where id = v_tid2;

  -- 6. admin_play_tester_approve: user thường -> FORBIDDEN; admin -> approved=1; gọi lại -> 0; rỗng/501 -> PT_BAD
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.admin_play_tester_approve(array[v_tid]);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('FORBIDDEN' in v_err) = 0 then
    raise exception 'v114 (ca 6a): user thuong goi approve phai bao FORBIDDEN, nhan: %', v_err;
  end if;
  reset role;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_res := public.admin_play_tester_approve(array[v_tid]);
  if coalesce((v_res->>'approved')::int, -1) <> 1 then
    raise exception 'v114 (ca 6b): approve lan 1 phai tra approved=1, nhan: %', v_res;
  end if;

  v_res := public.admin_play_tester_approve(array[v_tid]);
  if coalesce((v_res->>'approved')::int, -1) <> 0 then
    raise exception 'v114 (ca 6c): approve lan 2 phai tra approved=0, nhan: %', v_res;
  end if;

  v_err := '';
  begin
    perform public.admin_play_tester_approve(array[]::bigint[]);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v114 (ca 6d): p_ids rong phai bao PT_BAD, nhan: %', v_err;
  end if;

  select array_agg(g::bigint) into v_big_ids from generate_series(1, 501) g;
  v_err := '';
  begin
    perform public.admin_play_tester_approve(v_big_ids);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v114 (ca 6e): p_ids 501 phan tu phai bao PT_BAD, nhan: %', v_err;
  end if;
  reset role;

  -- 7. A đổi Gmail (lùi updated_at lách PT_SLOW) -> quay về 'review'
  update public.play_testers
     set updated_at = now() - interval '60 seconds'
   where user_id = v_u1;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_res := public.play_tester_join('kt-v114-a2@example.com');
  if coalesce(v_res->'me'->>'status', '') <> 'review'
     or coalesce(v_res->'me'->>'gmail', '') <> 'kt-v114-a2@example.com' then
    raise exception 'v114 (ca 7): doi Gmail khi approve=true phai ve review: %', v_res->'me';
  end if;
  reset role;

  -- 8. admin_play_tester_cfg(approve=false) đẩy A sang 'pending'; user B nạp đúng 100000 join -> 'pending' ngay
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  v_cfg := public.admin_play_tester_cfg('{"approve": false}'::jsonb);
  if coalesce((v_cfg->>'approve')::boolean, true) is not false then
    raise exception 'v114 (ca 8a): approve=false khong luu: %', v_cfg;
  end if;
  reset role;

  if (select status from public.play_testers where id = v_tid) <> 'pending' then
    raise exception 'v114 (ca 8b): tat approve phai day A tu review sang pending';
  end if;

  insert into public.topups(user_id, memo, amount, status, done_at)
  values (v_u2, 'KTV114B1_' || left(replace(v_u2::text, '-', ''), 8), 100000, 'done', now());

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u2::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u2::text, 'role', 'authenticated')::text, true);
  v_res := public.play_tester_join('kt-v114-b@example.com');
  if coalesce(v_res->'me'->>'status', '') <> 'pending' then
    raise exception 'v114 (ca 8c): user B nap 100k join khi approve=false phai vao pending: %', v_res->'me';
  end if;
  reset role;

  -- 9. min_topup=0 -> C chưa nạp join được; cfg sai -> PT_BAD; set 'review' OK / 'abc' -> PT_BAD; check_violation
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  v_cfg := public.admin_play_tester_cfg('{"min_topup": 0}'::jsonb);
  if coalesce((v_cfg->>'min_topup')::int, -1) <> 0 then
    raise exception 'v114 (ca 9a): min_topup=0 khong luu: %', v_cfg;
  end if;

  foreach v_bad_one in array v_bad_cfgs loop
    v_err := '';
    begin
      perform public.admin_play_tester_cfg(v_bad_one);
    exception when others then
      v_err := sqlerrm;
    end;
    if position('PT_BAD' in v_err) = 0 then
      raise exception 'v114 (ca 9b): cfg sai % phai bao PT_BAD, nhan: %', v_bad_one, v_err;
    end if;
  end loop;

  v_lst := public.admin_play_tester_set(v_tid, 'review');
  if not exists (select 1 from jsonb_array_elements(coalesce(v_lst->'rows', '[]'::jsonb)) r
                 where (r->>'id')::bigint = v_tid and r->>'status' = 'review') then   -- đang ở vai authenticated: đọc qua kết quả RPC, không đọc thẳng bảng
    raise exception 'v114 (ca 9c): admin_play_tester_set(review) that bai';
  end if;

  v_err := '';
  begin
    perform public.admin_play_tester_set(v_tid, 'abc');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('PT_BAD' in v_err) = 0 then
    raise exception 'v114 (ca 9d): admin_play_tester_set(abc) phai bao PT_BAD, nhan: %', v_err;
  end if;
  reset role;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u3::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u3::text, 'role', 'authenticated')::text, true);
  v_res := public.play_tester_join('kt-v114-c@example.com');
  if coalesce(v_res->'me'->>'gmail', '') <> 'kt-v114-c@example.com' then
    raise exception 'v114 (ca 9e): user C chua nap join khi min_topup=0 that bai: %', v_res;
  end if;
  reset role;

  v_err := '';
  begin
    update public.play_testers set status = 'lung_tung' where id = v_tid;
  exception when check_violation then
    v_err := 'CHECK_VIOLATION';
  end;
  if v_err <> 'CHECK_VIOLATION' then
    raise exception 'v114 (ca 9f): trang thai lung_tung phai vi pham check_violation';
  end if;

  -- 10. play_tester_me() anon -> my_topup is null, v = 114
  set local role anon;
  perform set_config('request.jwt.claim.sub', '', true);
  perform set_config('request.jwt.claims', '{}', true);

  v_res := public.play_tester_me();
  if coalesce((v_res->>'v')::int, 0) <> 114
     or jsonb_typeof(v_res->'my_topup') <> 'null' then
    raise exception 'v114 (ca 10): anon play_tester_me() sai: %', v_res;
  end if;
  reset role;

  -- 11. play_track_note_once('kt:1') -> true lần 1, false lần 2
  delete from public.play_track_notes where k = 'kt:1';
  v_b1 := public.play_track_note_once('kt:1');
  v_b2 := public.play_track_note_once('kt:1');
  if v_b1 is not true or v_b2 is not false then
    raise exception 'v114 (ca 11): play_track_note_once sai (b1=%, b2=%)', v_b1, v_b2;
  end if;

  -- 12. play_track_runner_set: sai p_expect -> ok=false; đúng p_expect -> ok=true + cập nhật runner/next_runner
  v_res := public.play_track_runner_set('node-a', null, 'sai-may');
  if coalesce((v_res->>'ok')::boolean, true) is not false then
    raise exception 'v114 (ca 12a): sai p_expect phai tra ok=false, nhan: %', v_res;
  end if;

  v_res := public.play_track_runner_set('node-a', 'node-b', null);
  if coalesce((v_res->>'ok')::boolean, false) is not true
     or coalesce(v_res->>'runner', '') <> 'node-a'
     or coalesce(v_res->>'next_runner', '') <> 'node-b' then
    raise exception 'v114 (ca 12b): dung p_expect=null phai tra ok=true: %', v_res;
  end if;

  v_res := public.play_track_runner_set('node-b', 'node-c', 'sai-may');
  if coalesce((v_res->>'ok')::boolean, true) is not false
     or coalesce(v_res->>'runner', '') <> 'node-a' then
    raise exception 'v114 (ca 12c): sai p_expect sau khi da dat node-a phai tra ok=false: %', v_res;
  end if;

  v_res := public.play_track_runner_set('node-b', 'node-c', 'node-a');
  if coalesce((v_res->>'ok')::boolean, false) is not true
     or coalesce(v_res->>'runner', '') <> 'node-b'
     or coalesce(v_res->>'next_runner', '') <> 'node-c' then
    raise exception 'v114 (ca 12d): doi sang node-b dung p_expect that bai: %', v_res;
  end if;

  v_cfg := public._play_tester_cfg();
  if coalesce(v_cfg->>'runner', '') <> 'node-b'
     or coalesce(v_cfg->>'next_runner', '') <> 'node-c' then
    raise exception 'v114 (ca 12e): settings khong cap nhat runner/next_runner: %', v_cfg;
  end if;

  reset role;
  raise notice 'v114 kiem thu: TAT CA CAC CA DEU DAT!';
end $test_v114$;

rollback;
