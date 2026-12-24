-- =====================================================================================================
-- Kiểm thử SQL v115 (Doanh thu chuẩn #50 — rev_exclude, _nadm_refresh, _stats, admin_rev_exclude_*)
-- CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v115.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v115-doanh-thu-chuan.sql.
-- =====================================================================================================
begin;

do $test_v115$
declare
  v_rls        boolean;
  v_pol_cnt    int;
  v_priv_cnt   int;
  v_fn_cnt     int;
  v_trg_cnt    int;
  v_err        text;
  v_u1         uuid;
  v_u1_name    text;
  v_u1_email   text;
  v_u1_bal     bigint;
  v_u2         uuid;
  v_u2_name    text;
  v_u2_email   text;
  v_adm        uuid;
  v_adm_name   text;
  v_s0         jsonb;
  v_s1         jsonb;
  v_s2         jsonb;
  v_s3         jsonb;
  v_lst        jsonb;
  v_res        jsonb;
  v_today_str  text;
  v_nadm_bal   bigint;
  v_bi_ref1    text;
  v_bi_ref2    text;
begin
  -- 1. Kiểm bảng rev_exclude, RLS, 0 policy, quyền bảng/hàm và trigger
  if to_regclass('public.rev_exclude') is null then
    raise exception 'v115 (ca 1): thieu bang public.rev_exclude';
  end if;

  select relrowsecurity into v_rls from pg_class where oid = 'public.rev_exclude'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v115 (ca 1): rev_exclude phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies
   where schemaname = 'public' and tablename = 'rev_exclude';
  if v_pol_cnt <> 0 then
    raise exception 'v115 (ca 1): rev_exclude phai co 0 policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name = 'rev_exclude'
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v115 (ca 1): rev_exclude con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  select count(*) into v_fn_cnt
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname in (
       '_rev_excluded', '_rev_exclude_auto_trg', '_nadm_refresh',
       '_stats', 'admin_rev_exclude_list', 'admin_rev_exclude_set'
     )
     and p.prosecdef = true;
  if v_fn_cnt < 6 then
    raise exception 'v115 (ca 1): thieu ham security definer (chi thay %/6)', v_fn_cnt;
  end if;

  select count(*) into v_trg_cnt
    from pg_trigger
   where tgname = 'trg_rev_exclude_auto'
     and tgrelid = 'public.profiles'::regclass
     and not tgisinternal;
  if v_trg_cnt <> 1 then
    raise exception 'v115 (ca 1): thieu trigger trg_rev_exclude_auto tren public.profiles';
  end if;

  if has_function_privilege('anon', 'public._rev_excluded(uuid)', 'execute')
     or has_function_privilege('anon', 'public._nadm_refresh()', 'execute')
     or has_function_privilege('anon', 'public._stats()', 'execute')
     or has_function_privilege('anon', 'public.admin_rev_exclude_list()', 'execute')
     or has_function_privilege('anon', 'public.admin_rev_exclude_set(text, boolean, text)', 'execute') then
    raise exception 'v115 (ca 1): anon KHONG duoc goi cac ham v115';
  end if;

  if has_function_privilege('authenticated', 'public._rev_excluded(uuid)', 'execute')
     or has_function_privilege('authenticated', 'public._nadm_refresh()', 'execute')
     or has_function_privilege('authenticated', 'public._stats()', 'execute') then
    raise exception 'v115 (ca 1): authenticated KHONG duoc goi ham noi bo _rev_excluded / _nadm_refresh / _stats';
  end if;

  if not has_function_privilege('authenticated', 'public.admin_rev_exclude_list()', 'execute')
     or not has_function_privilege('authenticated', 'public.admin_rev_exclude_set(text, boolean, text)', 'execute') then
    raise exception 'v115 (ca 1): authenticated phai goi duoc admin_rev_exclude_list / admin_rev_exclude_set';
  end if;

  -- Chọn 2 tài khoản thường chưa bị loại và 1 admin
  select id, username, email into v_u1, v_u1_name, v_u1_email
    from public.profiles
   where coalesce(role, '') <> 'admin'
     and not coalesce(locked, false)
     and not exists (select 1 from public.rev_exclude rx where rx.user_id = profiles.id)
     and coalesce(email, '') not ilike '%@example.com'
   order by id
   limit 1;

  select id, username, email into v_u2, v_u2_name, v_u2_email
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
     and not coalesce(p.locked, false)
     and p.id <> v_u1
     and not exists (select 1 from public.rev_exclude rx where rx.user_id = p.id)
     and coalesce(p.email, '') not ilike '%@example.com'
   order by exists(select 1 from public.topups t where t.user_id = p.id and t.status = 'done'), p.id
   limit 1;

  select id, username into v_adm, v_adm_name
    from public.profiles
   where role = 'admin' and not coalesce(locked, false)
   order by id
   limit 1;

  if v_u1 is null or v_u2 is null then
    raise exception 'v115: can it nhat 2 tai khoan thuong chua bi loai trong profiles';
  end if;
  if v_adm is null then
    raise exception 'v115: can it nhat 1 tai khoan admin khong khoa trong profiles';
  end if;

  -- 2. Kiểm người thường gọi RPC admin -> NOT_ADMIN
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u1::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u1::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.admin_rev_exclude_list();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('NOT_ADMIN' in v_err) = 0 then
    raise exception 'v115 (ca 2a): user thuong goi admin_rev_exclude_list phai bao NOT_ADMIN, nhan: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.admin_rev_exclude_set(v_u1::text, true, 'thu');
  exception when others then
    v_err := sqlerrm;
  end;
  if position('NOT_ADMIN' in v_err) = 0 then
    raise exception 'v115 (ca 2b): user thuong goi admin_rev_exclude_set phai bao NOT_ADMIN, nhan: %', v_err;
  end if;
  reset role;

  -- 3. Kiểm validate tham số admin_rev_exclude_set: rỗng -> RX_BAD; lạ -> RX_NOT_FOUND; admin -> RX_ADMIN
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_err := '';
  begin
    perform public.admin_rev_exclude_set('   ', true, null);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('RX_BAD' in v_err) = 0 then
    raise exception 'v115 (ca 3a): key rong phai bao RX_BAD, nhan: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.admin_rev_exclude_set('khong_ton_tai_kt_v115', true, null);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('RX_NOT_FOUND' in v_err) = 0 then
    raise exception 'v115 (ca 3b): user khong ton tai phai bao RX_NOT_FOUND, nhan: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.admin_rev_exclude_set(v_adm_name, true, null);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('RX_ADMIN' in v_err) = 0 then
    raise exception 'v115 (ca 3c): loai tai khoan admin phai bao RX_ADMIN, nhan: %', v_err;
  end if;
  reset role;

  -- 4. Kiểm trigger tự động loại email @example.com
  update public.profiles set email = 'kt-v115-auto@example.com' where id = v_u2;
  if not exists (select 1 from public.rev_exclude where user_id = v_u2 and auto = true) then
    raise exception 'v115 (ca 4a): trigger trg_rev_exclude_auto khong tu them email @example.com';
  end if;
  -- Khôi phục email và gỡ khỏi rev_exclude để kiểm phần tiếp theo
  delete from public.rev_exclude where user_id = v_u2;
  update public.profiles set email = v_u2_email where id = v_u2;

  -- 5. Tạo dữ liệu thử cho v_u1 (nạp đủ 4 kênh + đơn hàng + số dư) và v_u2 (admin cộng tiền, 0 nạp done) + bank_in
  update public.topups set status = 'pending' where user_id = v_u2 and status = 'done';
  update public.profiles set balance = balance + 120000 where id = v_u1 returning balance into v_u1_bal;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  v_s0 := public.admin_stats()::jsonb;
  reset role;

  insert into public.topups(user_id, memo, amount, status, done_at, via)
  values
    (v_u1, 'KTV115_B_' || left(replace(v_u1::text, '-', ''), 8), 100000, 'done', now(), 'sepay'),
    (v_u1, 'KTV115_C_' || left(replace(v_u1::text, '-', ''), 8),  50000, 'done', now(), 'crypto'),
    (v_u1, 'KTV115_P_' || left(replace(v_u1::text, '-', ''), 8),  30000, 'done', now(), 'play'),
    (v_u1, 'KTV115_M_' || left(replace(v_u1::text, '-', ''), 8),  20000, 'done', now(), null);

  insert into public.orders(user_id, product_name, qty, total, items, status)
  values (v_u1, 'Don kiem thu v115', 1, 75000, 'kt-v115', 'done');

  v_bi_ref1 := 'KTV115_BI1_' || left(replace(v_u1::text, '-', ''), 8);
  v_bi_ref2 := 'KTV115_BI2_' || left(replace(v_u1::text, '-', ''), 8);
  if to_regprocedure('public._bank_in_log(text,bigint,text,text,bigint,uuid)') is not null then
    perform public._bank_in_log(v_bi_ref1, 100000, 'KTV115_AUTO', 'auto', null, v_u1);
    perform public._bank_in_log(v_bi_ref2,  45000, 'KTV115_UNM', 'unmatched', null, null);
  else
    insert into public.bank_in(ref, amount, memo, state)
    values
      (v_bi_ref1, 100000, 'KTV115_AUTO', 'auto'),
      (v_bi_ref2,  45000, 'KTV115_UNM', 'unmatched');
  end if;

  -- Admin cộng tiền cho v_u2: ghi thẳng 1 dòng money_log via = 'admin_adjust_balance' (giống dòng trigger ghi khi admin bấm cộng tiền trên web;
  -- gọi admin_adjust_balance trong khối DO thì trigger ghi via theo khối DO, không phải tên hàm)
  insert into public.money_log(user_id, field, delta, before, after, via)
  values (v_u2, 'balance', 250000, 0, 250000, 'admin_adjust_balance');

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_s1 := public.admin_stats()::jsonb;
  v_today_str := to_char(now() at time zone 'Asia/Ho_Chi_Minh', 'YYYY-MM-DD');

  if coalesce((v_s1->>'rev_v')::int, 0) <> 115 then
    raise exception 'v115 (ca 5a): admin_stats.rev_v phai = 115, nhan: %', v_s1->>'rev_v';
  end if;

  if (v_s1->'cash'->'today'->>'bank')::bigint - (v_s0->'cash'->'today'->>'bank')::bigint <> 100000
     or (v_s1->'cash'->'today'->>'crypto')::bigint - (v_s0->'cash'->'today'->>'crypto')::bigint <> 50000
     or (v_s1->'cash'->'today'->>'play')::bigint - (v_s0->'cash'->'today'->>'play')::bigint <> 30000
     or (v_s1->'cash'->'today'->>'manual')::bigint - (v_s0->'cash'->'today'->>'manual')::bigint <> 20000
     or (v_s1->'cash'->'today'->>'total')::bigint - (v_s0->'cash'->'today'->>'total')::bigint <> 200000 then
    raise exception 'v115 (ca 5b): cash.today khong khop cac kenh nap: s0=%, s1=%', v_s0->'cash'->'today', v_s1->'cash'->'today';
  end if;

  if (v_s1->'bank_in'->'today'->>'sum')::bigint - (v_s0->'bank_in'->'today'->>'sum')::bigint <> 145000
     or (v_s1->'bank_in'->'today'->>'unmatched')::bigint - (v_s0->'bank_in'->'today'->>'unmatched')::bigint <> 45000
     or (v_s1->'bank_in'->'today'->>'n_unmatched')::bigint - (v_s0->'bank_in'->'today'->>'n_unmatched')::bigint <> 1 then
    raise exception 'v115 (ca 5c): bank_in.today sai: s0=%, s1=%', v_s0->'bank_in'->'today', v_s1->'bank_in'->'today';
  end if;

  if (v_s1->'admin_credit'->>'today')::bigint - (v_s0->'admin_credit'->>'today')::bigint <> 250000
     or (v_s1->'admin_credit'->>'month')::bigint - (v_s0->'admin_credit'->>'month')::bigint <> 250000
     or (v_s1->'admin_credit'->>'all')::bigint - (v_s0->'admin_credit'->>'all')::bigint <> 250000 then
    raise exception 'v115 (ca 5d): admin_credit khong tang 250000: s0=%, s1=%', v_s0->'admin_credit', v_s1->'admin_credit';
  end if;

  if jsonb_array_length(v_s1->'days') <> 14
     or coalesce(v_s1->'days'->0->>'d', '') <> v_today_str then
    raise exception 'v115 (ca 5e): days phai gom 14 ngay va phan tu dau la hom nay (%): %', v_today_str, v_s1->'days'->0;
  end if;

  -- Kiểm suggest có v_u2 (được admin cộng tiền, chưa nạp done) và KHÔNG có v_u1 (đã nạp done)
  v_lst := public.admin_rev_exclude_list()::jsonb;
  if not exists (
    select 1 from jsonb_array_elements(v_lst->'suggest') e
     where (e->>'user_id')::uuid = v_u2
  ) then
    raise exception 'v115 (ca 5f): suggest phai chua tai khoan u2 duoc admin cong tien ma khong nap';
  end if;
  if exists (
    select 1 from jsonb_array_elements(v_lst->'suggest') e
     where (e->>'user_id')::uuid = v_u1
  ) then
    raise exception 'v115 (ca 5g): suggest KHONG duoc chua u1 da co lenh nap thanh cong';
  end if;

  -- 6. Loại v_u1 bằng UUID -> nadm views & admin_stats bỏ nạp/đơn/số dư của v_u1, nhưng bank_in GIỮ NGUYÊN
  v_res := public.admin_rev_exclude_set(v_u1::text, true, 'Khách thử v115')::jsonb;
  if coalesce((v_res->>'ok')::boolean, false) is not true
     or coalesce((v_res->>'on')::boolean, false) is not true
     or (v_res->>'user_id')::uuid <> v_u1 then
    raise exception 'v115 (ca 6a): admin_rev_exclude_set(on=true) sai: %', v_res;
  end if;

  v_s2 := public.admin_stats()::jsonb;
  if (v_s2->>'excluded_n')::int <> (v_s1->>'excluded_n')::int + 1 then
    raise exception 'v115 (ca 6b): excluded_n phai tang 1 (s1=%, s2=%)', v_s1->>'excluded_n', v_s2->>'excluded_n';
  end if;
  if (v_s1->'cash'->'today'->>'total')::bigint - (v_s2->'cash'->'today'->>'total')::bigint < 200000 then
    raise exception 'v115 (ca 6c): loai u1 phai giam cash.today it nhat 200000';
  end if;
  if (v_s1->>'revenue_today')::bigint - (v_s2->>'revenue_today')::bigint < 75000 then
    raise exception 'v115 (ca 6d): loai u1 phai giam revenue_today it nhat 75000';
  end if;
  if (v_s1->>'balance_total')::bigint - (v_s2->>'balance_total')::bigint <> v_u1_bal then
    raise exception 'v115 (ca 6e): loai u1 phai giam balance_total dung bang so du u1 (%)', v_u1_bal;
  end if;
  if (v_s2->'bank_in'->'today'->>'sum')::bigint <> (v_s1->'bank_in'->'today'->>'sum')::bigint then
    raise exception 'v115 (ca 6f): bank_in KHONG duoc thay doi khi loai nguoi dung';
  end if;

  v_lst := public.admin_rev_exclude_list()::jsonb;
  if not exists (
    select 1 from jsonb_array_elements(v_lst->'rows') e
     where (e->>'user_id')::uuid = v_u1
       and e->>'reason' = 'Khách thử v115'
       and coalesce((e->>'auto')::boolean, true) is false
       and (e->>'topup')::bigint >= 200000
       and (e->>'spent_month')::bigint >= 75000
  ) then
    raise exception 'v115 (ca 6g): admin_rev_exclude_list.rows thieu hoac sai thong tin u1: %', v_lst->'rows';
  end if;
  reset role;

  -- Kiểm trực tiếp nadm.profiles.balance = 0 cho v_u1 và _rev_excluded(v_u1) = true
  if not public._rev_excluded(v_u1) or not public._rev_excluded(v_adm) then
    raise exception 'v115 (ca 6h): _rev_excluded phai tra true cho u1 va admin';
  end if;
  select balance into v_nadm_bal from nadm.profiles where id = v_u1;
  if coalesce(v_nadm_bal, -1) <> 0 then
    raise exception 'v115 (ca 6i): nadm.profiles.balance cua u1 phai = 0, nhan: %', v_nadm_bal;
  end if;

  -- 7. Loại v_u2 bằng username -> admin_credit giảm 250000 và biến mất khỏi suggest
  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  perform public.admin_rev_exclude_set(v_u2_name, true, 'Cong tien thu');
  v_s3 := public.admin_stats()::jsonb;
  if (v_s2->'admin_credit'->>'today')::bigint - (v_s3->'admin_credit'->>'today')::bigint < 250000 then
    raise exception 'v115 (ca 7a): loai u2 phai giam admin_credit.today it nhat 250000';
  end if;

  v_lst := public.admin_rev_exclude_list()::jsonb;
  if exists (
    select 1 from jsonb_array_elements(v_lst->'suggest') e
     where (e->>'user_id')::uuid = v_u2
  ) then
    raise exception 'v115 (ca 7b): sau khi loai u2, suggest khong duoc con u2';
  end if;

  -- 8. Gỡ v_u1 bằng email -> khôi phục số liệu trong admin_stats()
  v_res := public.admin_rev_exclude_set(v_u1_email, false)::jsonb;
  if coalesce((v_res->>'ok')::boolean, false) is not true
     or coalesce((v_res->>'on')::boolean, true) is not false then
    raise exception 'v115 (ca 8a): admin_rev_exclude_set(on=false) sai: %', v_res;
  end if;

  v_s3 := public.admin_stats()::jsonb;
  if (v_s3->'cash'->'today'->>'total')::bigint <> (v_s1->'cash'->'today'->>'total')::bigint then
    raise exception 'v115 (ca 8b): sau khi go u1, cash.today phai tro ve nhu cu';
  end if;
  reset role;

  if public._rev_excluded(v_u1) then
    raise exception 'v115 (ca 8c): sau khi go u1, _rev_excluded(u1) phai la false';
  end if;

  reset role;
  raise notice 'v115 kiem thu: TAT CA CAC CA DEU DAT!';
end $test_v115$;

rollback;
