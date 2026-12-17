-- =====================================================================================================
-- CloudBlue v103 — FILE KIỂM THỬ LÌ XÌ TẾT (CHẠY TRONG GIAO DỊCH BEGIN ... ROLLBACK — KHÔNG ĐỂ LẠI DỮ LIỆU)
--   Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v103-li-xi-tet.sql.
-- =====================================================================================================
begin;

-- 1. Kiểm tra đủ bảng, RLS và hàm
do $$
declare
  v_rls_cfg  boolean;
  v_rls_open boolean;
  v_fn_cnt   int;
begin
  select relrowsecurity into v_rls_cfg  from pg_class where oid = 'public.tet_lixi_cfg'::regclass;
  select relrowsecurity into v_rls_open from pg_class where oid = 'public.tet_lixi_open'::regclass;
  if not coalesce(v_rls_cfg, false) or not coalesce(v_rls_open, false) then
    raise exception 'FAIL: Chưa bật RLS cho tet_lixi_cfg / tet_lixi_open';
  end if;

  select count(*) into v_fn_cnt
    from pg_proc
   where pronamespace = 'public'::regnamespace
     and proname in ('tet_lixi_status', 'tet_lixi_open', 'admin_tet_lixi_get', 'admin_tet_lixi_save', 'admin_tet_lixi_reset');
  if v_fn_cnt <> 5 then
    raise exception 'FAIL: Thiếu hàm v103 (chỉ có %/5)', v_fn_cnt;
  end if;
end $$;

-- 2. Tạo hàm phụ tạm trong giao dịch để kiểm 1000 lần bốc có khớp tổng rate hay không
create or replace function pg_temp.sim_lixi_1000(p_prizes jsonb)
returns table(draws int, hits int, hit_pct numeric, expected_pct numeric)
language plpgsql as $$
declare
  v_i    int;
  v_roll bigint;
  v_acc  bigint;
  v_item jsonb;
  v_hits int := 0;
  v_exp  numeric := 0;
begin
  select coalesce(sum((x->>'rate')::numeric), 0) into v_exp
    from jsonb_array_elements(p_prizes) x;

  for v_i in 1..1000 loop
    v_roll := public._wheel_rand(10000);
    v_acc := 0;
    for v_item in select value from jsonb_array_elements(p_prizes) loop
      v_acc := v_acc + round(greatest(0, coalesce((v_item->>'rate')::numeric, 0)) * 100)::bigint;
      if v_roll < v_acc then
        v_hits := v_hits + 1;
        exit;
      end if;
    end loop;
  end loop;

  return query select 1000, v_hits, round(v_hits / 10.0, 2), v_exp;
end $$;

-- 3. Kiểm luồng khách mở 1 lần, mở lại trả kết quả cũ, slot 7 lỗi, tắt thì LIXI_OFF, và mô phỏng 1000 lần bốc
do $$
declare
  v_uid   uuid;
  v_st    jsonb;
  v_r1    jsonb;
  v_r2    jsonb;
  v_err   text;
  v_sim   record;
  v_priz  jsonb;
begin
  -- Lấy 1 tài khoản khách tạm (ưu tiên khách hiện có trong profiles; ROLLBACK sẽ trả về nguyên trạng)
  select id into v_uid from public.profiles order by created_at desc limit 1;
  if v_uid is null then
    v_uid := gen_random_uuid();
    insert into auth.users(id, email) values (v_uid, 'test_v103@example.invalid');
  end if;

  -- Bật lì xì với mùa kiểm thử riêng
  update public.tet_lixi_cfg
     set "on" = true,
         season = '__test_v103__',
         starts_at = null,
         ends_at = null,
         need_topup = 0,
         days = 7,
         prizes = '[{"pct":40,"rate":5},{"pct":35,"rate":10},{"pct":30,"rate":15},{"pct":25,"rate":20},{"pct":20,"rate":25}]'::jsonb
   where id = 1;

  -- Giả phiên đăng nhập JWT cho khách tạm
  perform set_config('request.jwt.claims', json_build_object('sub', v_uid::text, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', v_uid::text, true);

  -- 3a. Kiểm trạng thái chưa mở (KHÔNG lộ bảng prizes)
  v_st := public.tet_lixi_status();
  if (v_st->>'on')::boolean is not true or (v_st->>'opened')::boolean is not false or v_st ? 'prizes' then
    raise exception 'FAIL 3a: tet_lixi_status sai: %', v_st;
  end if;

  -- 3b. Slot 7 phải báo BAD_SLOT
  begin
    perform public.tet_lixi_open(7);
    raise exception 'FAIL 3b: slot 7 không báo lỗi';
  exception when others then
    v_err := sqlerrm;
    if v_err <> 'BAD_SLOT' then
      raise exception 'FAIL 3b: kỳ vọng BAD_SLOT, nhận: %', v_err;
    end if;
  end;

  -- 3c. Mở bao số 3 lần đầu
  v_r1 := public.tet_lixi_open(3);
  if (v_r1->>'ok')::boolean is not true or (v_r1->>'slot')::int <> 3 then
    raise exception 'FAIL 3c: kết quả mở lần 1 sai: %', v_r1;
  end if;

  -- 3d. Mở lại bao số 5 → PHẢI trả lại đúng kết quả cũ (slot 3, cùng mã)
  v_r2 := public.tet_lixi_open(5);
  if v_r2 <> v_r1 then
    raise exception 'FAIL 3d: mở lần 2 không trả kết quả cũ! r1=% r2=%', v_r1, v_r2;
  end if;

  -- 3e. Kiểm trạng thái sau khi mở
  v_st := public.tet_lixi_status();
  if (v_st->>'opened')::boolean is not true or (v_st->'result'->>'slot')::int <> 3 then
    raise exception 'FAIL 3e: status sau mở sai: %', v_st;
  end if;

  -- 3f. Tắt lì xì → báo LIXI_OFF
  update public.tet_lixi_cfg set "on" = false where id = 1;
  begin
    perform public.tet_lixi_open(1);
    raise exception 'FAIL 3f: đã tắt nhưng không báo LIXI_OFF';
  exception when others then
    v_err := sqlerrm;
    if v_err <> 'LIXI_OFF' then
      raise exception 'FAIL 3f: kỳ vọng LIXI_OFF, nhận: %', v_err;
    end if;
  end;

  -- 3g. Mô phỏng 1000 lần bốc: tỷ lệ trúng phải gần tổng rate (75% ± 6%)
  select prizes into v_priz from public.tet_lixi_cfg where id = 1;
  select * into v_sim from pg_temp.sim_lixi_1000(v_priz);
  if abs(v_sim.hit_pct - v_sim.expected_pct) > 6.0 then
    raise exception 'FAIL 3g: 1000 lần bốc trúng % phần trăm (kỳ vọng ~% phần trăm)', v_sim.hit_pct, v_sim.expected_pct;
  end if;

  raise notice 'PASS ALL v103 checks! r1=% · sim1000=%/1000 (% %% vs kỳ vọng % %%)',
    v_r1, v_sim.hits, v_sim.hit_pct, v_sim.expected_pct;
end $$;

-- Trả lại trạng thái sạch tuyệt đối
rollback;
