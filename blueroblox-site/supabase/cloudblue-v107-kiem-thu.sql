-- =====================================================================================================
-- Kiểm thử SQL v107 (#246) — CHẠY AN TOÀN TRONG GIAO DỊCH (BEGIN ... ROLLBACK), KHÔNG SỬA DỮ LIỆU THẬT.
-- Chỉ RAISE EXCEPTION khi có kết quả sai so với đặc tả v107.
-- =====================================================================================================
begin;

do $test_v107$
declare
  v_got bigint;
  v_err text;
  v_cat jsonb;
  v_prod_v107 jsonb := jsonb_build_object(
    'on', true,
    'split_days', 15,
    'price_short', 0,
    'price_long', 6500,
    'model_prices', '{}'::jsonb,
    'rules', jsonb_build_array(
      jsonb_build_object('model', '', 'days', 1, 'price', 20000),
      jsonb_build_object('model', '', 'days', 3, 'price', 40000)
    ),
    'tiers', jsonb_build_array(
      jsonb_build_object('days', 15,  'pct', 2),
      jsonb_build_object('days', 20,  'pct', 3),
      jsonb_build_object('days', 30,  'pct', 5),
      jsonb_build_object('days', 60,  'pct', 5),
      jsonb_build_object('days', 80,  'pct', 6),
      jsonb_build_object('days', 90,  'pct', 7),
      jsonb_build_object('days', 120, 'pct', 10),
      jsonb_build_object('days', 160, 'pct', 13)
    ),
    'chips', jsonb_build_array(1, 3, 7, 15, 30, 60, 90),
    'custom', true
  );
  v_cfg2 jsonb := jsonb_build_object(
    'on', true,
    'split_days', 10,
    'price_short', 9000,
    'price_long', 6000,
    'model_prices', '{}'::jsonb,
    'rules', '[]'::jsonb,
    'tiers', jsonb_build_array(jsonb_build_object('days', 30, 'pct', 10)),
    'chips', jsonb_build_array(2, 5, 10, 30),
    'custom', true
  );
  v_cfg3 jsonb := v_cfg2 || jsonb_build_object(
    'model_prices', jsonb_build_object(
      's10', jsonb_build_object('short', 10000, 'long', 8000)
    )
  );
  v_legacy_v104 jsonb := jsonb_build_object(
    'on', true,
    'price_1', 6500,
    'price_1_model', '',
    'def_on', true,
    'min_days', 10,
    'rules', jsonb_build_array(jsonb_build_object('model', '', 'days', 1, 'price', 25000)),
    'tiers', jsonb_build_array(
      jsonb_build_object('days', 10, 'pct', 10),
      jsonb_build_object('days', 30, 'pct', 30)
    )
  );
begin
  -- (1) Cấu hình prod sau khi chuyển sang v107 (s9 price_day 6500, s10 price_day 7500)
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_prod_v107)
   where id = 1;

  v_got := public._real_unit_total('s9', 6500, 1);
  if v_got <> 20000 then raise exception '1: s9 1d=% (ky vong 20000 goi)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 3);
  if v_got <> 40000 then raise exception '1: s9 3d=% (ky vong 40000 goi)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 7);
  if v_got <> 45500 then raise exception '1: s9 7d=% (ky vong 45500)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 14);
  if v_got <> 91000 then raise exception '1: s9 14d=% (ky vong 91000)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 15);
  if v_got <> 95500 then raise exception '1: s9 15d=% (ky vong 95500)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 30);
  if v_got <> 185200 then raise exception '1: s9 30d=% (ky vong 185200)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 60);
  if v_got <> 370500 then raise exception '1: s9 60d=% (ky vong 370500)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 90);
  if v_got <> 544000 then raise exception '1: s9 90d=% (ky vong 544000)', v_got; end if;

  v_got := public._real_from_day('s9', 6500);
  if v_got <> 6000 then raise exception '1: s9 from_day=% (ky vong 6000)', v_got; end if;

  -- s10 (7500) trên cùng cấu hình prod
  if public._real_unit_total('s10', 7500, 1)  <> 20000  then raise exception '1: s10 1d sai'; end if;
  if public._real_unit_total('s10', 7500, 3)  <> 40000  then raise exception '1: s10 3d sai'; end if;
  if public._real_unit_total('s10', 7500, 7)  <> 52500  then raise exception '1: s10 7d sai'; end if;
  if public._real_unit_total('s10', 7500, 14) <> 105000 then raise exception '1: s10 14d sai'; end if;
  if public._real_unit_total('s10', 7500, 15) <> 95500  then raise exception '1: s10 15d sai'; end if;
  if public._real_unit_total('s10', 7500, 30) <> 185200 then raise exception '1: s10 30d sai'; end if;
  if public._real_unit_total('s10', 7500, 90) <> 544000 then raise exception '1: s10 90d sai'; end if;
  if public._real_from_day('s10', 7500) <> 6000 then raise exception '1: s10 from_day sai'; end if;

  -- Kiểm realphone_catalog() trả đủ khoá mới trong day_price
  v_cat := public.realphone_catalog();
  if coalesce((v_cat->'day_price'->>'split_days')::int, 0) <> 15
     or not (v_cat->'day_price' ? 'price_short')
     or not (v_cat->'day_price' ? 'price_long')
     or not (v_cat->'day_price' ? 'model_prices')
     or not (v_cat->'day_price' ? 'chips')
     or not (v_cat->'day_price' ? 'custom') then
    raise exception '1: realphone_catalog() thieu khoa moi trong day_price: %', v_cat->'day_price';
  end if;

  -- (2) Cấu hình thử thêm: split 10, short 9000, long 6000, tiers {30:10}, không gói
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_cfg2)
   where id = 1;

  v_got := public._real_unit_total('s9', 6500, 5);
  if v_got <> 45000 then raise exception '2: s9 5d=% (ky vong 45000)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 10);
  if v_got <> 60000 then raise exception '2: s9 10d=% (ky vong 60000)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 30);
  if v_got <> 162000 then raise exception '2: s9 30d=% (ky vong 162000)', v_got; end if;

  v_got := public._real_from_day('s9', 6500);
  if v_got <> 5400 then raise exception '2: s9 from_day=% (ky vong 5400)', v_got; end if;

  -- (3) model_prices s10 {short:10000, long:8000}
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_cfg3)
   where id = 1;

  v_got := public._real_unit_total('s10', 7500, 5);
  if v_got <> 50000 then raise exception '3: s10 5d=% (ky vong 50000)', v_got; end if;

  v_got := public._real_unit_total('s10', 7500, 10);
  if v_got <> 80000 then raise exception '3: s10 10d=% (ky vong 80000)', v_got; end if;

  v_got := public._real_unit_total('s9', 6500, 5);
  if v_got <> 45000 then raise exception '3: s9 5d phai giu 45000, nhan %', v_got; end if;

  -- (4) on = false → m.price_day * d
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', jsonb_build_object('on', false))
   where id = 1;

  if public._real_unit_total('s9', 6500, 10) <> 65000 then raise exception '4: s9 off sai'; end if;
  if public._real_unit_total('s10', 7500, 10) <> 75000 then raise exception '4: s10 off sai'; end if;
  if public._real_from_day('s9', 6500) <> 6500 then raise exception '4: s9 from_day off sai'; end if;

  -- (5) Tương thích ngược v104 (không có split_days)
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_legacy_v104)
   where id = 1;

  v_err := '';
  begin
    perform public._real_unit_total('s9', 6500, 5);
  exception when others then
    v_err := sqlerrm;
  end;
  if position('REAL_MIN_DAYS:10' in v_err) = 0 then
    raise exception '5: legacy v104 5d phai bao REAL_MIN_DAYS:10, nhan: %', v_err;
  end if;
  if public._real_unit_total('s9', 6500, 10) <> 58500 then
    raise exception '5: legacy v104 10d sai';
  end if;

  raise notice 'v107 kiem thu: TAT CA 5 CA DEU DAT!';
end $test_v107$;

rollback;
