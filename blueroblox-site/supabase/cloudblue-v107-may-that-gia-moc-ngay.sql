-- =====================================================================================================
-- CloudBlue v107 (17/12/2026) — #246 · MÁY THẬT: GIÁ THEO MỐC NGÀY + NÚT SỐ NGÀY TÙY CHỈNH
--   CHỈ áp dụng cho Máy thật (real_models / realphone_* / real_day_price).
--   KHÔNG đụng Cloud Phone (ĐT đám mây), VPS, Tết, Noel, lì xì, GSF / real_block.
-- -----------------------------------------------------------------------------------------------------
-- settings.data.real_day_price (chế độ mới khi có split_days trong 2..365):
--   {
--     on: true|false,
--     split_days: 2..365,                         -- "MỐC NGÀY" (dưới mốc: short, từ mốc trở lên: long)
--     price_short: 0..10000000,                   -- giá/ngày khi thuê DƯỚI mốc (0 = price_day của mẫu)
--     price_long: 0..10000000,                    -- giá/ngày mặc định khi thuê TỪ mốc (0 = price_day)
--     model_prices: { "<mid>": { short, long } }, -- giá riêng từng mẫu (tuỳ chọn; 0/thiếu = giá chung)
--     tiers: [{ days: 2..365, pct: 1..70 }],      -- giảm thêm khi thuê lâu, CHỈ áp cho phần TỪ mốc
--     rules: [{ model, days: 1..90, price }],     -- gói giá cố định đúng N ngày (tuỳ chọn)
--     chips: [int],                               -- nút số ngày trong hộp thuê & gia hạn (1..max_days, ≤10)
--     custom: true|false                          -- cho khách tự nhập số ngày (mặc định true)
--   }
--
-- Chế độ mới (có split_days): KHÔNG còn lỗi REAL_MIN_DAYS.
--   - d < split_days: gói cố định khớp đúng d ngày (nếu có), ngược lại short(m) * d.
--   - d >= split_days: min(gói cố định nếu có, disc(long(m) * d, tier(d))).
-- Thiếu split_days: giữ y nguyên công thức v104 (tương thích ngược cho tới khi chuyển cấu hình).
--
-- Chạy lại nhiều lần an toàn (idempotent). KHÔNG sửa realphone_order / realphone_renew / realphone_promo_check
-- vì cả 3 hàm đã gọi public._real_unit_total(...) từ v101.
-- =====================================================================================================

-- ---------- 1. Đọc & chuẩn hoá cấu hình giá theo ngày máy thật (v107) ----------
create or replace function public._real_day_price_cfg()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v107 (17/12/2026)
declare
  raw jsonb;
  v_on boolean := false;
  v_max_days int := 90;
  v_has_split boolean := false;
  v_split int := 0;
  v_pshort bigint := 0;
  v_plong bigint := 0;
  v_mprices jsonb := '{}'::jsonb;
  v_chips jsonb := '[]'::jsonb;
  v_custom boolean := true;
  v_p1 bigint := 0;
  v_p1m text := '';
  v_def_on boolean := false;
  v_min_days int := 1;
  v_rules jsonb := '[]'::jsonb;
  v_tiers jsonb := '[]'::jsonb;
begin
  select case when jsonb_typeof(s.data->'real_day_price') = 'object' then s.data->'real_day_price' end
    into raw
    from public.settings s
   where s.id = 1;

  if raw is null then
    return jsonb_build_object('on', false);
  end if;

  v_on := lower(coalesce(raw->>'on', '')) = 'true';
  if not v_on then
    return jsonb_build_object('on', false);
  end if;

  if to_regprocedure('public._real_max_days()') is not null then
    v_max_days := greatest(1, least(90, coalesce(public._real_max_days(), 90)));
  end if;

  -- Chuẩn hoá rules (dùng chung v104 & v107)
  if jsonb_typeof(raw->'rules') = 'array' then
    select coalesce(
      jsonb_agg(jsonb_build_object('model', t.rm, 'days', t.rd, 'price', t.rp) order by t.ord),
      '[]'::jsonb
    )
      into v_rules
      from (
        select rm, rd, rp, ord
          from (
            select distinct on (rm, rd) rm, rd, rp, ord
              from (
                select left(trim(coalesce(el->>'model', '')), 40) as rm,
                       (el->>'days')::int as rd,
                       (el->>'price')::bigint as rp,
                       ord
                  from jsonb_array_elements(raw->'rules') with ordinality as x(el, ord)
                 where jsonb_typeof(el) = 'object'
                   and coalesce(el->>'days', '') ~ '^[0-9]{1,3}$'
                   and coalesce(el->>'price', '') ~ '^[0-9]{1,9}$'
                   and (el->>'days')::int between 1 and 90
                   and (el->>'price')::bigint between 1 and 100000000
              ) s
             order by rm, rd, ord
          ) u
         order by ord
         limit 20
      ) t;
  end if;

  -- Chuẩn hoá tiers (dùng chung v104 & v107)
  if jsonb_typeof(raw->'tiers') = 'array' then
    select coalesce(
      jsonb_agg(jsonb_build_object('days', t.d, 'pct', t.p) order by t.d asc),
      '[]'::jsonb
    )
      into v_tiers
      from (
        select d, p
          from (
            select distinct on (d) d, p, ord
              from (
                select (el->>'days')::int as d,
                       (el->>'pct')::int as p,
                       ord
                  from jsonb_array_elements(raw->'tiers') with ordinality as x(el, ord)
                 where jsonb_typeof(el) = 'object'
                   and coalesce(el->>'days', '') ~ '^[0-9]{1,3}$'
                   and coalesce(el->>'pct', '') ~ '^[0-9]{1,3}$'
                   and (el->>'days')::int between 2 and 365
                   and (el->>'pct')::int between 1 and 70
              ) s
             order by d, ord
          ) u
         order by ord
         limit 8
      ) t;
  end if;

  -- Kiểm tra chế độ mới v107 (có split_days hợp lệ 2..365)
  if raw ? 'split_days'
     and coalesce(raw->>'split_days', '') ~ '^[0-9]{1,3}$'
     and (raw->>'split_days')::int between 2 and 365 then
    v_has_split := true;
    v_split := (raw->>'split_days')::int;
  end if;

  if v_has_split then
    v_pshort := case when coalesce(raw->>'price_short', '') ~ '^[0-9]{1,8}$' then (raw->>'price_short')::bigint else 0 end;
    if v_pshort < 0 or v_pshort > 10000000 then v_pshort := 0; end if;

    v_plong := case when coalesce(raw->>'price_long', '') ~ '^[0-9]{1,8}$' then (raw->>'price_long')::bigint else 0 end;
    if v_plong < 0 or v_plong > 10000000 then v_plong := 0; end if;

    if jsonb_typeof(raw->'model_prices') = 'object' then
      select coalesce(
        jsonb_object_agg(t.mid, jsonb_build_object('short', t.ms, 'long', t.ml)),
        '{}'::jsonb
      )
        into v_mprices
        from (
          select distinct on (mid) mid, ms, ml
            from (
              select left(trim(e.key), 40) as mid,
                     case
                       when coalesce(e.value->>'short', '') ~ '^[0-9]{1,8}$'
                            and (e.value->>'short')::bigint between 0 and 10000000
                       then (e.value->>'short')::bigint else 0
                     end as ms,
                     case
                       when coalesce(e.value->>'long', '') ~ '^[0-9]{1,8}$'
                            and (e.value->>'long')::bigint between 0 and 10000000
                       then (e.value->>'long')::bigint else 0
                     end as ml
                from jsonb_each(raw->'model_prices') as e(key, value)
               where jsonb_typeof(e.value) = 'object'
                 and left(trim(e.key), 40) <> ''
            ) s
           where ms > 0 or ml > 0
           order by mid
        ) t;
    end if;

    if jsonb_typeof(raw->'chips') = 'array' then
      select coalesce(jsonb_agg(t.d order by t.d asc), '[]'::jsonb)
        into v_chips
        from (
          select d
            from (
              select distinct (el)::int as d
                from jsonb_array_elements_text(raw->'chips') as x(el)
               where el ~ '^[0-9]{1,3}$'
                 and (el)::int between 1 and v_max_days
            ) s
           order by d asc
           limit 10
        ) t;
    end if;

    v_custom := lower(coalesce(raw->>'custom', 'true')) <> 'false';

    return jsonb_build_object(
      'on', true,
      'split_days', v_split,
      'price_short', v_pshort,
      'price_long', v_plong,
      'model_prices', v_mprices,
      'rules', v_rules,
      'tiers', v_tiers,
      'chips', v_chips,
      'custom', v_custom
    );
  end if;

  -- Nhánh tương thích ngược v104 (khi chưa có split_days)
  v_p1 := case when coalesce(raw->>'price_1', '') ~ '^[0-9]{1,9}$' then (raw->>'price_1')::bigint else 0 end;
  if v_p1 < 0 or v_p1 > 100000000 then v_p1 := 0; end if;
  v_p1m := left(trim(coalesce(raw->>'price_1_model', '')), 40);

  v_def_on := lower(coalesce(raw->>'def_on', '')) = 'true';
  if coalesce(raw->>'min_days', '') ~ '^[0-9]{1,3}$' then
    v_min_days := (raw->>'min_days')::int;
    if v_min_days < 1 or v_min_days > 90 then
      v_min_days := 1;
    end if;
  else
    v_min_days := 1;
  end if;

  if v_p1 <= 0
     and jsonb_array_length(v_rules) = 0
     and not v_def_on
     and jsonb_array_length(v_tiers) = 0 then
    return jsonb_build_object('on', false);
  end if;

  return jsonb_build_object(
    'on', true,
    'price_1', v_p1,
    'price_1_model', v_p1m,
    'rules', v_rules,
    'def_on', v_def_on,
    'min_days', v_min_days,
    'tiers', v_tiers
  );
end $function$;

revoke all on function public._real_day_price_cfg() from public;
revoke all on function public._real_day_price_cfg() from anon, authenticated;

-- ---------- 2. Tính giá 1 máy thật cho p_days ngày (v107) ----------
create or replace function public._real_unit_total(
  p_model text,
  p_price_day bigint,
  p_days integer
)
returns bigint
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v107 (17/12/2026)
declare
  cfg jsonb;
  v_mid text := trim(coalesce(p_model, ''));
  v_days int := greatest(1, coalesce(p_days, 1));
  v_pday bigint := greatest(0, coalesce(p_price_day, 0));
  v_split int := 0;
  v_pshort bigint := 0;
  v_plong bigint := 0;
  v_ms bigint := 0;
  v_ml bigint := 0;
  v_short bigint := 0;
  v_long bigint := 0;
  v_calc bigint := 0;
  v_base bigint := 0;
  v_p1 bigint := 0;
  v_p1m text := '';
  v_def_on boolean := false;
  v_min_days int := 1;
  v_hit bigint := null;
  v_glob bigint := null;
  v_pk bigint := null;
  v_pct int := 0;
  v_raw bigint := 0;
  v_disc bigint := 0;
  v_dp bigint := null;
  el jsonb;
  r_m text;
  r_d int;
  r_p bigint;
  t_d int;
  t_p int;
begin
  cfg := public._real_day_price_cfg();
  if coalesce(cfg->>'on', '') <> 'true' then
    return v_pday * v_days;
  end if;

  -- Tìm gói cố định khớp đúng v_days ngày (gói riêng mẫu trước, gói chung sau)
  if jsonb_typeof(cfg->'rules') = 'array' then
    for el in select value from jsonb_array_elements(cfg->'rules') loop
      r_m := trim(coalesce(el->>'model', ''));
      r_d := coalesce((el->>'days')::int, 0);
      r_p := coalesce((el->>'price')::bigint, 0);
      if r_d = v_days and r_p > 0 then
        if r_m = v_mid and v_mid <> '' and v_hit is null then
          v_hit := r_p;
        elsif r_m = '' and v_glob is null then
          v_glob := r_p;
        end if;
      end if;
    end loop;
  end if;
  v_pk := coalesce(v_hit, v_glob);

  -- Tìm bậc giảm lớn nhất có days <= v_days
  if jsonb_typeof(cfg->'tiers') = 'array' then
    for el in select value from jsonb_array_elements(cfg->'tiers') loop
      t_d := coalesce((el->>'days')::int, 0);
      t_p := coalesce((el->>'pct')::int, 0);
      if t_d >= 2 and t_d <= v_days and t_p > v_pct then
        v_pct := t_p;
      end if;
    end loop;
  end if;

  -- Chế độ mới v107 (Mốc ngày — có split_days)
  if cfg ? 'split_days'
     and coalesce(cfg->>'split_days', '') ~ '^[0-9]{1,3}$'
     and (cfg->>'split_days')::int between 2 and 365 then
    v_split := (cfg->>'split_days')::int;
    v_pshort := coalesce((cfg->>'price_short')::bigint, 0);
    v_plong := coalesce((cfg->>'price_long')::bigint, 0);
    if v_mid <> '' and jsonb_typeof(cfg->'model_prices'->v_mid) = 'object' then
      v_ms := coalesce(((cfg->'model_prices'->v_mid)->>'short')::bigint, 0);
      v_ml := coalesce(((cfg->'model_prices'->v_mid)->>'long')::bigint, 0);
    end if;
    v_short := case when v_ms > 0 then v_ms when v_pshort > 0 then v_pshort else v_pday end;
    v_long  := case when v_ml > 0 then v_ml when v_plong  > 0 then v_plong  else v_pday end;

    if v_days < v_split then
      -- Dưới mốc: gói cố định khớp đúng ngày (vd 1n=20k, 3n=40k) ưu tiên, ngược lại short(m) * d
      if v_pk is not null then
        return v_pk;
      end if;
      return v_short * v_days;
    end if;

    -- Từ mốc trở lên: disc(long(m) * d, tier(d)); nếu có gói cố định thì lấy giá rẻ nhất
    v_raw := v_long * v_days;
    v_calc := case when v_pct > 0 then ((v_raw * (100 - v_pct)) / 10000) * 100 else v_raw end;
    if v_pk is not null then
      return least(v_pk, v_calc);
    end if;
    return v_calc;
  end if;

  -- Nhánh tương thích ngược v104 (thiếu split_days)
  v_p1 := coalesce((cfg->>'price_1')::bigint, 0);
  v_p1m := trim(coalesce(cfg->>'price_1_model', ''));
  v_base := case when v_p1 > 0 and (v_p1m = '' or v_p1m = v_mid) then v_p1 else v_pday end;

  v_raw := v_base * v_days;
  v_disc := case when v_pct > 0 then ((v_raw * (100 - v_pct)) / 10000) * 100 else v_raw end;

  v_def_on := lower(coalesce(cfg->>'def_on', '')) = 'true';
  v_min_days := greatest(1, least(90, coalesce((cfg->>'min_days')::int, 1)));

  if v_def_on then
    if v_days >= v_min_days then
      v_dp := v_disc;
    else
      v_dp := null;
    end if;

    if v_pk is null and v_dp is null then
      raise exception 'REAL_MIN_DAYS:%', v_min_days;
    end if;
    if v_pk is not null and v_dp is not null then
      return least(v_pk, v_dp);
    end if;
    return coalesce(v_pk, v_dp);
  end if;

  if v_pk is not null then
    return v_pk;
  end if;
  return v_disc;
end $function$;

revoke all on function public._real_unit_total(text, bigint, integer) from public;
revoke all on function public._real_unit_total(text, bigint, integer) from anon, authenticated;

-- ---------- 3. Giá thấp nhất / ngày để hiện ở MÀN CHÍNH (from_day · v107) ----------
create or replace function public._real_from_day(
  p_model text,
  p_price_day bigint
)
returns bigint
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v107 (17/12/2026)
declare
  cfg jsonb;
  v_mid text := trim(coalesce(p_model, ''));
  v_pday bigint := greatest(0, coalesce(p_price_day, 0));
  v_max_days int := 90;
  v_split int := 0;
  v_pshort bigint := 0;
  v_plong bigint := 0;
  v_ms bigint := 0;
  v_ml bigint := 0;
  v_short bigint := 0;
  v_long bigint := 0;
  v_p1 bigint := 0;
  v_p1m text := '';
  v_base bigint := 0;
  v_def_on boolean := false;
  v_max_pct int := 0;
  v_def_day bigint := 0;
  v_best numeric := null;
  el jsonb;
  t_d int;
  t_p int;
  r_d int;
  r_p bigint;
begin
  if v_pday <= 0 then
    return 0;
  end if;

  cfg := public._real_day_price_cfg();
  if coalesce(cfg->>'on', '') <> 'true' then
    return v_pday;
  end if;

  if to_regprocedure('public._real_max_days()') is not null then
    v_max_days := greatest(1, least(90, coalesce(public._real_max_days(), 90)));
  end if;

  if jsonb_typeof(cfg->'tiers') = 'array' then
    for el in select value from jsonb_array_elements(cfg->'tiers') loop
      t_d := coalesce((el->>'days')::int, 0);
      t_p := coalesce((el->>'pct')::int, 0);
      if t_d >= 2 and t_d <= v_max_days and t_p > v_max_pct then
        v_max_pct := t_p;
      end if;
    end loop;
  end if;

  -- Chế độ mới v107 (có split_days)
  if cfg ? 'split_days'
     and coalesce(cfg->>'split_days', '') ~ '^[0-9]{1,3}$'
     and (cfg->>'split_days')::int between 2 and 365 then
    v_split := (cfg->>'split_days')::int;
    v_pshort := coalesce((cfg->>'price_short')::bigint, 0);
    v_plong := coalesce((cfg->>'price_long')::bigint, 0);
    if v_mid <> '' and jsonb_typeof(cfg->'model_prices'->v_mid) = 'object' then
      v_ms := coalesce(((cfg->'model_prices'->v_mid)->>'short')::bigint, 0);
      v_ml := coalesce(((cfg->'model_prices'->v_mid)->>'long')::bigint, 0);
    end if;
    v_short := case when v_ms > 0 then v_ms when v_pshort > 0 then v_pshort else v_pday end;
    v_long  := case when v_ml > 0 then v_ml when v_plong  > 0 then v_plong  else v_pday end;

    v_best := v_short::numeric;
    if v_split <= v_max_days then
      v_def_day := case when v_max_pct > 0 then ((v_long * (100 - v_max_pct)) / 10000) * 100 else v_long end;
      if v_def_day::numeric < v_best then
        v_best := v_def_day::numeric;
      end if;
    end if;

    if jsonb_typeof(cfg->'rules') = 'array' then
      for r_d, r_p in
        with raw_r as (
          select trim(coalesce(x.el->>'model', '')) as rm,
                 coalesce((x.el->>'days')::int, 0) as rd,
                 coalesce((x.el->>'price')::bigint, 0) as rp,
                 x.ord
            from jsonb_array_elements(cfg->'rules') with ordinality as x(el, ord)
           where coalesce((x.el->>'days')::int, 0) between 1 and v_max_days
             and coalesce((x.el->>'price')::bigint, 0) > 0
             and (trim(coalesce(x.el->>'model', '')) = ''
                  or (v_mid <> '' and trim(coalesce(x.el->>'model', '')) = v_mid))
        ),
        eff_r as (
          select distinct on (rd) rd, rp
            from raw_r
           order by rd, (case when rm = v_mid and v_mid <> '' then 0 else 1 end), ord
        )
        select rd, rp from eff_r
      loop
        if (r_p::numeric / r_d::numeric) < v_best then
          v_best := r_p::numeric / r_d::numeric;
        end if;
      end loop;
    end if;

    return greatest(100::bigint, (floor(v_best / 100.0)::bigint) * 100);
  end if;

  -- Nhánh tương thích ngược v104
  v_p1 := coalesce((cfg->>'price_1')::bigint, 0);
  v_p1m := trim(coalesce(cfg->>'price_1_model', ''));
  v_base := case when v_p1 > 0 and (v_p1m = '' or v_p1m = v_mid) then v_p1 else v_pday end;
  v_def_on := lower(coalesce(cfg->>'def_on', '')) = 'true';

  if v_def_on then
    v_def_day := case when v_max_pct > 0 then ((v_base * (100 - v_max_pct)) / 10000) * 100 else v_base end;
  else
    if jsonb_typeof(cfg->'tiers') = 'array' and jsonb_array_length(cfg->'tiers') > 0 then
      v_def_day := case when v_max_pct > 0 then ((v_base * (100 - v_max_pct)) / 10000) * 100 else v_base end;
    else
      v_def_day := v_base;
    end if;
  end if;
  v_best := v_def_day::numeric;

  if jsonb_typeof(cfg->'rules') = 'array' then
    for r_d, r_p in
      with raw_r as (
        select trim(coalesce(x.el->>'model', '')) as rm,
               coalesce((x.el->>'days')::int, 0) as rd,
               coalesce((x.el->>'price')::bigint, 0) as rp,
               x.ord
          from jsonb_array_elements(cfg->'rules') with ordinality as x(el, ord)
         where coalesce((x.el->>'days')::int, 0) >= 1
           and coalesce((x.el->>'price')::bigint, 0) > 0
           and (trim(coalesce(x.el->>'model', '')) = ''
                or (v_mid <> '' and trim(coalesce(x.el->>'model', '')) = v_mid))
      ),
      eff_r as (
        select distinct on (rd) rd, rp
          from raw_r
         order by rd, (case when rm = v_mid and v_mid <> '' then 0 else 1 end), ord
      )
      select rd, rp from eff_r
    loop
      if (r_p::numeric / r_d::numeric) < v_best then
        v_best := r_p::numeric / r_d::numeric;
      end if;
    end loop;
  end if;

  return greatest(100::bigint, (floor(v_best / 100.0)::bigint) * 100);
end $function$;

revoke all on function public._real_from_day(text, bigint) from public;
revoke all on function public._real_from_day(text, bigint) from anon, authenticated;

-- ---------- 4. Cập nhật realphone_catalog() trả day_price v107 + from_day mới ----------
create or replace function public.realphone_catalog()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v107 (17/12/2026)
declare
  t jsonb;
  v_on boolean := false;
  v_hours int;
  v_price bigint;
  v_min_topup bigint;
  v_per int;
  v_model text;
  v_since timestamptz;
  v_note text;
  v_note_en text;
  v_uid uuid := auth.uid();
  v_topup bigint := 0;
  v_used int := 0;
  v_test jsonb := jsonb_build_object('on', false);
  v_me jsonb := null;
  v_models jsonb;
begin
  if to_regprocedure('public._real_test_cfg()') is not null then
    t := public._real_test_cfg();
    v_on := coalesce(t->>'on', '') = 'true';
    if v_on then
      v_hours     := case when coalesce(t->>'hours', '')     ~ '^[0-9]{1,3}$'  then (t->>'hours')::int else 2 end;
      v_price     := case when coalesce(t->>'price', '')     ~ '^[0-9]{1,10}$' then (t->>'price')::bigint else 0 end;
      v_min_topup := case when coalesce(t->>'min_topup', '') ~ '^[0-9]{1,12}$' then (t->>'min_topup')::bigint else 100000 end;
      v_per       := case when coalesce(t->>'per_user', '')  ~ '^[0-9]{1,3}$'  then (t->>'per_user')::int else 1 end;
      v_model     := trim(coalesce(t->>'model', ''));
      v_since     := case when coalesce(t->>'since', '')     ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then (t->>'since')::timestamptz end;
      v_note      := left(coalesce(t->>'note', ''), 200);
      v_note_en   := left(coalesce(t->>'note_en', ''), 200);

      if v_hours between 1 and 72 and v_price >= 0 and v_min_topup >= 0 and v_per between 1 and 10 then
        if v_uid is not null then
          select coalesce(sum(tp.amount), 0)::bigint into v_topup
            from public.topups tp
           where tp.user_id = v_uid and tp.status = 'done';

          select count(*)::int into v_used
            from public.cloud_phones cp
           where cp.user_id = v_uid
             and cp.real_test = true
             and cp.status <> 'error'
             and cp.created_at >= coalesce(v_since, '-infinity'::timestamptz);

          v_me := jsonb_build_object(
            'topup', v_topup,
            'used', v_used,
            'need', greatest(0::bigint, v_min_topup - v_topup),
            'ok', (v_topup >= v_min_topup and v_used < v_per)
          );
        end if;

        v_test := jsonb_build_object(
          'on', true,
          'hours', v_hours,
          'price', v_price,
          'model', v_model,
          'min_topup', v_min_topup,
          'per_user', v_per,
          'since', v_since,
          'note', v_note,
          'note_en', v_note_en,
          'me', v_me
        );
      end if;
    end if;
  end if;

  select coalesce(
    jsonb_agg(
      jsonb_build_object(
        'id', m.id, 'name', m.name, 'android', m.android, 'ram', m.ram, 'cpu', m.cpu,
        'res', m.res, 'price_day', m.price_day,
        'from_day', public._real_from_day(m.id, m.price_day),
        'note', m.note,
        'stock', (select count(*) from public.real_devices d
                   where d.model_id = m.id and d.status = 'ready' and d.phone_id is null
                     and d.node is not null and d.serial is not null
                     and d.last_seen > now() - interval '3 minutes'),
        'total', (select count(*) from public.real_devices d
                   where d.model_id = m.id and d.status in ('ready', 'rented'))
      ) order by m.sort, m.name
    ), '[]'::jsonb)
    into v_models
    from public.real_models m where m.active;

  return jsonb_build_object(
    'name', coalesce(nullif(trim((select data ->> 'real_name' from public.settings where id = 1)), ''), 'BlueReal'),
    'on', coalesce(lower((select data ->> 'real_on' from public.settings where id = 1)), '') <> 'false',
    'max_days', public._real_max_days(),
    'models', v_models,
    'test', v_test,
    'day_price', public._real_day_price_cfg()
  );
end $function$;

-- ---------- 5. Chuyển cấu hình prod sang chế độ Mốc ngày (CHỈ khi chưa có split_days) ----------
do $mig_v107$
declare
  raw jsonb;
  v_max_days int := 90;
  v_on boolean := false;
  v_def_on boolean := false;
  v_min_days int := 7;
  v_split int := 7;
  v_p1 bigint := 0;
  v_p1m text := '';
  v_plong bigint := 0;
  v_mprices jsonb := '{}'::jsonb;
  v_rules jsonb := '[]'::jsonb;
  v_tiers jsonb := '[]'::jsonb;
  v_chips jsonb := '[]'::jsonb;
  v_new jsonb;
begin
  select case when jsonb_typeof(s.data->'real_day_price') = 'object' then s.data->'real_day_price' end
    into raw
    from public.settings s
   where s.id = 1;

  if raw is not null
     and not (raw ? 'split_days'
              and coalesce(raw->>'split_days', '') ~ '^[0-9]{1,3}$'
              and (raw->>'split_days')::int between 2 and 365) then
    if to_regprocedure('public._real_max_days()') is not null then
      v_max_days := greatest(1, least(90, coalesce(public._real_max_days(), 90)));
    end if;

    v_on := lower(coalesce(raw->>'on', '')) = 'true';
    v_def_on := lower(coalesce(raw->>'def_on', '')) = 'true';
    if coalesce(raw->>'min_days', '') ~ '^[0-9]{1,3}$' then
      v_min_days := (raw->>'min_days')::int;
    else
      v_min_days := 7;
    end if;
    v_split := case when v_def_on and v_min_days between 2 and 365 then v_min_days else 7 end;

    v_p1 := case when coalesce(raw->>'price_1', '') ~ '^[0-9]{1,8}$' then (raw->>'price_1')::bigint else 0 end;
    if v_p1 < 0 or v_p1 > 10000000 then v_p1 := 0; end if;
    v_p1m := left(trim(coalesce(raw->>'price_1_model', '')), 40);

    if v_p1m = '' then
      v_plong := v_p1;
      v_mprices := '{}'::jsonb;
    elsif v_p1 > 0 then
      v_plong := 0;
      v_mprices := jsonb_build_object(v_p1m, jsonb_build_object('short', 0, 'long', v_p1));
    else
      v_plong := 0;
      v_mprices := '{}'::jsonb;
    end if;

    v_rules := coalesce(case when jsonb_typeof(raw->'rules') = 'array' then raw->'rules' end, '[]'::jsonb);
    v_tiers := coalesce(case when jsonb_typeof(raw->'tiers') = 'array' then raw->'tiers' end, '[]'::jsonb);

    select coalesce(jsonb_agg(t.d order by t.d asc), '[]'::jsonb)
      into v_chips
      from (
        select d
          from (
            select distinct d
              from (
                select unnest(array[1, 3, 7, 15, 30, 60, 90]) as d
                union all
                select (el->>'days')::int as d
                  from jsonb_array_elements(v_rules) as x(el)
                 where jsonb_typeof(el) = 'object'
                   and coalesce(el->>'days', '') ~ '^[0-9]{1,3}$'
              ) u
             where d between 1 and v_max_days
          ) s
         order by d asc
         limit 10
      ) t;

    v_new := jsonb_build_object(
      'on', v_on,
      'split_days', v_split,
      'price_short', 0,
      'price_long', v_plong,
      'model_prices', v_mprices,
      'tiers', v_tiers,
      'rules', v_rules,
      'chips', v_chips,
      'custom', true
    );

    update public.settings
       set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_day_price', v_new)
     where id = 1;
  end if;
end $mig_v107$;

-- ---------- 6. Mốc an toàn cho web (settings.data.real_day_price_v = 107) ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"real_day_price_v": 107}'::jsonb
 where id = 1;

notify pgrst, 'reload schema';
