-- =====================================================================================================
-- Kiểm thử SQL v106 (#245 + #241) — CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v106.
-- Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v106-may-that-gsf-bao-mat.sql.
-- =====================================================================================================
begin;

do $test_v106$
declare
  v_rls      boolean;
  v_pol_cnt  int;
  v_priv_cnt int;
  v_err      text;
  v_ver      text;
  v_adm_id   uuid;
  v_res      jsonb;
  v_list     jsonb;
  v_sample   text := '3829104756182930471';
begin
  -- 1. Kiểm settings.data.real_gsf_v = 106
  select coalesce(data->>'real_gsf_v', '') into v_ver
    from public.settings where id = 1;
  if v_ver <> '106' then
    raise exception 'v106: settings.data.real_gsf_v phai = 106, nhan duoc: %', v_ver;
  end if;

  -- 2. Kiểm bảng real_gsf_reg: tồn tại, bật RLS, 0 policy, không cấp quyền cho anon / authenticated
  if to_regclass('public.real_gsf_reg') is null then
    raise exception 'v106: thieu bang public.real_gsf_reg';
  end if;

  select relrowsecurity into v_rls
    from pg_class where oid = 'public.real_gsf_reg'::regclass;
  if not coalesce(v_rls, false) then
    raise exception 'v106: real_gsf_reg phai bat RLS';
  end if;

  select count(*) into v_pol_cnt
    from pg_policies where schemaname = 'public' and tablename = 'real_gsf_reg';
  if v_pol_cnt <> 0 then
    raise exception 'v106: real_gsf_reg phai KHONG co policy (hien co %)', v_pol_cnt;
  end if;

  select count(*) into v_priv_cnt
    from information_schema.role_table_grants
   where table_schema = 'public'
     and table_name = 'real_gsf_reg'
     and grantee in ('anon', 'authenticated');
  if v_priv_cnt <> 0 then
    raise exception 'v106: real_gsf_reg con cap quyen cho anon/authenticated (%)', v_priv_cnt;
  end if;

  -- 3. Kiểm quyền EXECUTE trên 2 hàm admin_real_gsf_list & admin_real_gsf_mark
  if has_function_privilege('anon', 'public.admin_real_gsf_list()', 'execute') then
    raise exception 'v106: anon KHONG duoc goi admin_real_gsf_list()';
  end if;
  if has_function_privilege('anon', 'public.admin_real_gsf_mark(text, boolean)', 'execute') then
    raise exception 'v106: anon KHONG duoc goi admin_real_gsf_mark(text, boolean)';
  end if;
  if not has_function_privilege('authenticated', 'public.admin_real_gsf_list()', 'execute') then
    raise exception 'v106: authenticated phai goi duoc admin_real_gsf_list()';
  end if;
  if not has_function_privilege('authenticated', 'public.admin_real_gsf_mark(text, boolean)', 'execute') then
    raise exception 'v106: authenticated phai goi duoc admin_real_gsf_mark(text, boolean)';
  end if;

  -- 4. Kiểm ràng buộc check (gsf ~ '^[0-9]{6,25}$')
  v_err := '';
  begin
    insert into public.real_gsf_reg(gsf) values ('not-a-number');
  exception when check_violation then
    v_err := 'CHECK_OK';
  end;
  if v_err <> 'CHECK_OK' then
    raise exception 'v106: rang buoc check gsf khong chan chuoi sai dinh dang';
  end if;

  v_err := '';
  begin
    insert into public.real_gsf_reg(gsf) values ('12345');
  exception when check_violation then
    v_err := 'CHECK_OK';
  end;
  if v_err <> 'CHECK_OK' then
    raise exception 'v106: rang buoc check gsf khong chan chuoi qua ngan (<6 so)';
  end if;

  -- 5. Kiểm gọi hàm khi KHÔNG phải admin phải báo NOT_ADMIN
  perform set_config('request.jwt.claim.sub', '00000000-0000-4000-8000-000000000000', true);
  perform set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-000000000000","role":"authenticated"}', true);
  v_err := '';
  begin
    perform public.admin_real_gsf_list();
  exception when others then
    v_err := sqlerrm;
  end;
  if position('NOT_ADMIN' in v_err) = 0 then
    raise exception 'v106: khach goi admin_real_gsf_list() phai bao NOT_ADMIN, nhan duoc: %', v_err;
  end if;

  v_err := '';
  begin
    perform public.admin_real_gsf_mark(v_sample, true);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('NOT_ADMIN' in v_err) = 0 then
    raise exception 'v106: khach goi admin_real_gsf_mark() phai bao NOT_ADMIN, nhan duoc: %', v_err;
  end if;

  -- 6. Nếu có sẵn tài khoản admin trong profiles → giả lập admin gọi mark(true) → list → mark(false)
  select id into v_adm_id
    from public.profiles
   where role = 'admin' and not coalesce(locked, false)
   limit 1;

  if v_adm_id is not null then
    perform set_config('request.jwt.claim.sub', v_adm_id::text, true);
    -- is_admin() (v98) cần aal2 khi admin đã bật 2 lớp → giả lập phiên aal2 TRONG giao dịch kiểm thử (rollback, không đụng tài khoản thật)
    perform set_config('request.jwt.claims', jsonb_build_object('sub', v_adm_id::text, 'role', 'authenticated', 'aal', 'aal2')::text, true);

    -- Từ chối GSF sai dạng
    v_err := '';
    begin
      perform public.admin_real_gsf_mark('abc123', true);
    exception when others then
      v_err := sqlerrm;
    end;
    if position('INVALID_GSF' in v_err) = 0 then
      raise exception 'v106: GSF sai dang phai bao INVALID_GSF, nhan duoc: %', v_err;
    end if;

    -- Đánh dấu đã đăng ký
    v_res := public.admin_real_gsf_mark(v_sample, true);
    if coalesce((v_res->>'ok')::boolean, false) is not true or (v_res->>'reg')::boolean is not true then
      raise exception 'v106: admin_real_gsf_mark(true) tra ve sai: %', v_res;
    end if;

    -- Danh sách phải chứa v_sample
    v_list := public.admin_real_gsf_list();
    if not exists (
      select 1 from jsonb_array_elements(v_list) e
       where e->>'gsf' = v_sample and (e->>'reg')::boolean = true
    ) then
      raise exception 'v106: admin_real_gsf_list() khong thay ma vua danh dau: %', v_list;
    end if;

    -- Bỏ đánh dấu → xoá khỏi bảng
    v_res := public.admin_real_gsf_mark(v_sample, false);
    if coalesce((v_res->>'ok')::boolean, false) is not true or (v_res->>'reg')::boolean is not false then
      raise exception 'v106: admin_real_gsf_mark(false) tra ve sai: %', v_res;
    end if;
    if exists (select 1 from public.real_gsf_reg where gsf = v_sample) then
      raise exception 'v106: sau khi mark(false) van con dong trong real_gsf_reg';
    end if;
  end if;

  raise notice 'v106 kiem thu: TAT CA CAC CA DEU DAT!';
end $test_v106$;

rollback;
