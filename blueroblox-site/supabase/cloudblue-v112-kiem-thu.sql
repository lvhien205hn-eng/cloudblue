-- =====================================================================================================
-- Kiểm thử SQL v112 (Theo dõi tiến độ lên CH Play — tách riêng không sửa bảng/hàm cũ)
-- CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v112.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v112-theo-doi-ch-play.sql.
-- =====================================================================================================
begin;

do $test_v112$
declare
  v_rls      boolean;
  v_pol_cnt  int;
  v_priv_cnt int;
  v_fn_cnt   int;
  v_err      text;
  v_u        uuid;
  v_adm      uuid;
  v_res      jsonb;
  v_blocked  boolean := false;
begin
  -- 1. Kiểm bảng public.play_track: tồn tại, bật RLS, 0 policy, anon / authenticated không có quyền bảng
  if to_regclass('public.play_track') is null then
    raise exception 'v112: thieu bang public.play_track';
  end if;

  select relrowsecurity into v_rls
    from pg_class where oid = 'public.play_track'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v112: play_track phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies where schemaname = 'public' and tablename = 'play_track';
  if v_pol_cnt <> 0 then
    raise exception 'v112: play_track phai KHONG co policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name = 'play_track'
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v112: play_track con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  -- 2. Kiểm hàm public.admin_play_track(): tồn tại, prosecdef = true, phân quyền execute đúng
  select count(*) into v_fn_cnt
    from pg_proc p
    join pg_namespace n on n.oid = p.pronamespace
   where n.nspname = 'public'
     and p.proname = 'admin_play_track'
     and p.prosecdef = true;
  if v_fn_cnt < 1 then
    raise exception 'v112: thieu ham public.admin_play_track security definer';
  end if;

  if has_function_privilege('anon', 'public.admin_play_track()', 'execute') then
    raise exception 'v112: anon KHONG duoc goi admin_play_track()';
  end if;

  if not has_function_privilege('authenticated', 'public.admin_play_track()', 'execute') then
    raise exception 'v112: authenticated phai goi duoc admin_play_track()';
  end if;

  -- 3. Thử chèn dòng id = 2 → phải bị chặn bởi ràng buộc check (id = 1)
  v_blocked := false;
  begin
    insert into public.play_track(id) values (2);
  exception when check_violation then
    v_blocked := true;
  end;
  if not v_blocked then
    raise exception 'v112: chen dong id = 2 phai bi chan boi check (id = 1)';
  end if;

  -- 4. Người thường gọi admin_play_track() → lỗi chứa FORBIDDEN
  select id into v_u
    from public.profiles
   where coalesce(role, '') <> 'admin' and not coalesce(locked, false)
   order by created_at desc
   limit 1;
  if v_u is null then
    v_u := '00000000-0000-0000-0000-000000000000'::uuid;
  end if;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_u::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_u::text, 'role', 'authenticated')::text, true);

  v_err := '';
  begin
    perform public.admin_play_track();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('FORBIDDEN' in v_err) = 0 then
    raise exception 'v112: nguoi thuong goi admin_play_track() phai bao FORBIDDEN, nhan: %', v_err;
  end if;

  -- 5. Admin gọi admin_play_track() → có v = 112, data, updated_at
  reset role;
  select id into v_adm
    from public.profiles
   where role = 'admin' and not coalesce(locked, false)
   limit 1;

  if v_adm is null then
    raise exception 'v112: khong tim thay tai khoan admin de kiem thu';
  end if;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_res := public.admin_play_track();
  if coalesce((v_res->>'v')::int, 0) <> 112
     or not (v_res ? 'data')
     or not (v_res ? 'updated_at') then
    raise exception 'v112: admin_play_track() tra cau truc sai: %', v_res;
  end if;

  -- 6. Ghi thử data = '{"ver":1,"checked_at":"x"}' rồi admin đọc lại thấy đúng
  reset role;
  insert into public.play_track(id, data, updated_at)
  values (1, '{"ver":1,"checked_at":"x"}'::jsonb, now())
  on conflict (id) do update
    set data = excluded.data,
        updated_at = excluded.updated_at;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_res := public.admin_play_track();
  if coalesce((v_res->>'v')::int, 0) <> 112
     or coalesce((v_res->'data'->>'ver')::int, 0) <> 1
     or coalesce(v_res->'data'->>'checked_at', '') <> 'x' then
    raise exception 'v112: admin doc lai data khong khop: %', v_res;
  end if;

  -- 7. Xoá dòng id = 1 trong giao dịch → admin đọc lại trả data = {} và updated_at = null
  reset role;
  delete from public.play_track where id = 1;

  set local role authenticated;
  perform set_config('request.jwt.claim.sub', v_adm::text, true);
  perform set_config('request.jwt.claims', json_build_object('sub', v_adm::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

  v_res := public.admin_play_track();
  if coalesce((v_res->>'v')::int, 0) <> 112
     or (v_res->'data') <> '{}'::jsonb
     or jsonb_typeof(v_res->'updated_at') <> 'null' then
    raise exception 'v112: khi khong co dong id=1 phai tra data={} va updated_at=null, nhan: %', v_res;
  end if;

  reset role;
  raise notice 'v112 OK';
end $test_v112$;

rollback;
