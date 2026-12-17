-- =====================================================================================================
-- Kiểm thử SQL v104 (#239) — CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v104.
-- =====================================================================================================
begin;

do $test_v104$
declare
  v_got bigint;
  v_err text;
  v_prod jsonb := jsonb_build_object(
    'on', true,
    'price_1', 6500,
    'price_1_model', '',
    'rules', jsonb_build_array(
      jsonb_build_object('model', '', 'days', 1,  'price', 25000),
      jsonb_build_object('model', '', 'days', 3,  'price', 40000),
      jsonb_build_object('model', '', 'days', 7,  'price', 55000),
      jsonb_build_object('model', '', 'days', 15, 'price', 100000),
      jsonb_build_object('model', '', 'days', 30, 'price', 170000),
      jsonb_build_object('model', '', 'days', 60, 'price', 300000),
      jsonb_build_object('model', '', 'days', 90, 'price', 432000)
    )
  );
  v_cfg_b jsonb := v_prod || jsonb_build_object(
    'def_on', true,
    'min_days', 10,
    'tiers', jsonb_build_array(
      jsonb_build_object('days', 10, 'pct', 10),
      jsonb_build_object('days', 30, 'pct', 30)
    )
  );
begin
  -- (a) Cấu hình prod hiện tại (v101) → giữ ĐÚNG giá đang thu
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_prod)
   where id = 1;

  if public._real_unit_total('s9', 6500, 1)  <> 25000  then raise exception 'a: s9 1d sai'; end if;
  if public._real_unit_total('s9', 6500, 3)  <> 40000  then raise exception 'a: s9 3d sai'; end if;
  if public._real_unit_total('s9', 6500, 7)  <> 55000  then raise exception 'a: s9 7d sai'; end if;
  if public._real_unit_total('s9', 6500, 15) <> 100000 then raise exception 'a: s9 15d sai'; end if;
  if public._real_unit_total('s9', 6500, 30) <> 170000 then raise exception 'a: s9 30d sai'; end if;
  if public._real_unit_total('s9', 6500, 60) <> 300000 then raise exception 'a: s9 60d sai'; end if;
  if public._real_unit_total('s9', 6500, 90) <> 432000 then raise exception 'a: s9 90d sai'; end if;
  if public._real_unit_total('s9', 6500, 10) <> 65000  then raise exception 'a: s9 10d phai la 65000'; end if;
  if public._real_unit_total('s10', 7500, 10) <> 65000 then raise exception 'a: s10 10d phai theo price_1=6500 -> 65000'; end if;
  if public._real_unit_total('s10', 7500, 30) <> 170000 then raise exception 'a: s10 30d sai'; end if;

  -- (c1) from_day cấu hình (a) → 4.800 (gói 90 ngày 432.000 / 90)
  v_got := public._real_from_day('s9', 6500);
  if v_got <> 4800 then raise exception 'c1: s9 from_day=% (ky vong 4800)', v_got; end if;
  v_got := public._real_from_day('s10', 7500);
  if v_got <> 4800 then raise exception 'c1: s10 from_day=% (ky vong 4800)', v_got; end if;

  -- (b) def_on + min_days 10 + price_1 6500 + tiers [{10,10},{30,30}]
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_cfg_b)
   where id = 1;

  v_got := public._real_unit_total('s9', 6500, 1);
  if v_got <> 25000 then raise exception 'b: 1d=% (ky vong 25000 goi le)', v_got; end if;

  v_err := '';
  begin
    perform public._real_unit_total('s9', 6500, 5);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('REAL_MIN_DAYS:10' in v_err) = 0 then
    raise exception 'b: 5d phai bao REAL_MIN_DAYS:10, nhan duoc: %', v_err;
  end if;

  v_got := public._real_unit_total('s9', 6500, 10);
  if v_got <> 58500 then raise exception 'b: 10d=% (ky vong 58500)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 30);
  if v_got <> 136500 then raise exception 'b: 30d=% (ky vong min(170000,136500)=136500)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 90);
  if v_got <> 409500 then raise exception 'b: 90d=% (ky vong min(432000,409500)=409500)', v_got; end if;

  -- (c2) from_day cấu hình (b) → 4.500 (disc(6500, 30) = floor(4550/100)*100 = 4500)
  v_got := public._real_from_day('s9', 6500);
  if v_got <> 4500 then raise exception 'c2: s9 from_day=% (ky vong 4500)', v_got; end if;
  v_got := public._real_from_day('s10', 7500);
  if v_got <> 4500 then raise exception 'c2: s10 from_day=% (ky vong 4500)', v_got; end if;

  -- (d) on = false → price_day * d
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', jsonb_build_object('on', false))
   where id = 1;

  if public._real_unit_total('s9', 6500, 10) <> 65000 then raise exception 'd: s9 off sai'; end if;
  if public._real_unit_total('s10', 7500, 10) <> 75000 then raise exception 'd: s10 off sai'; end if;
  if public._real_from_day('s9', 6500) <> 6500 then raise exception 'd: s9 from_day off sai'; end if;
  if public._real_from_day('s10', 7500) <> 7500 then raise exception 'd: s10 from_day off sai'; end if;

  raise notice 'v104 kiem thu: TAT CA 4 CA (a, b, c, d) DEU DAT!';
end $test_v104$;

rollback;
