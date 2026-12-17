-- =====================================================================================================
-- CloudBlue v104 (17/12/2026) — #239 · GIÁ MẶC ĐỊNH × SỐ NGÀY + BÁN TỪ N NGÀY + GIẢM THEO SỐ NGÀY
--                                       + LUÔN HIỆN GIÁ THẤP NHẤT (MÁY THẬT · BlueReal)
--   CHỈ áp dụng cho Máy thật (real_models / realphone_* / real_day_price).
--   KHÔNG đụng Cloud Phone (ĐT đám mây), VPS, Tết, Noel.
-- -----------------------------------------------------------------------------------------------------
-- settings.data.real_day_price (THÊM khoá mới, giữ nguyên mọi khoá v101):
--   {
--     on: true|false,
--     price_1: 0 | số nguyên > 0 (Giá mặc định / ngày; 0 = dùng price_day của từng mẫu),
--     price_1_model: "" | "<model_id>",
--     rules: [{ model: "" | "<model_id>", days: 1..90, price: 1..100000000 }],
--     def_on: true|false,                     -- MỚI: bật "giá mặc định × số ngày khách nhập"
--     min_days: 1..90,                        -- MỚI: "Bán từ N ngày" (chỉ áp cho giá mặc định; thiếu = 1)
--     tiers: [{ days: 2..365, pct: 1..70 }]   -- MỚI: "Mua từ N ngày giảm X%", tối đa 8 bậc, days tăng dần
--   }
--
-- Chạy lại nhiều lần an toàn (idempotent). KHÔNG vá realphone_order / realphone_renew / realphone_promo_check
-- vì 3 hàm này đã gọi public._real_unit_total(...) từ v101. Lỗi REAL_MIN_DAYS:<N> đi thẳng ra từ _real_unit_total.
-- Cuối file đặt settings.data.real_day_price_v = 104 và reload schema PostgREST.
-- =====================================================================================================

-- ---------- 1. Đọc & chuẩn hoá cấu hình giá theo ngày máy thật (v104) ----------
create or replace function public._real_day_price_cfg()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v104 (17/12/2026)
declare
  raw jsonb;
  v_on boolean := false;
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

-- ---------- 2. Tính giá 1 máy thật cho p_days ngày (v104) ----------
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
-- v104 (17/12/2026)
declare
  cfg jsonb;
  v_mid text := trim(coalesce(p_model, ''));
  v_days int := greatest(1, coalesce(p_days, 1));
  v_pday bigint := greatest(0, coalesce(p_price_day, 0));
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

  v_p1 := coalesce((cfg->>'price_1')::bigint, 0);
  v_p1m := trim(coalesce(cfg->>'price_1_model', ''));
  v_base := case when v_p1 > 0 and (v_p1m = '' or v_p1m = v_mid) then v_p1 else v_pday end;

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

  if jsonb_typeof(cfg->'tiers') = 'array' then
    for el in select value from jsonb_array_elements(cfg->'tiers') loop
      t_d := coalesce((el->>'days')::int, 0);
      t_p := coalesce((el->>'pct')::int, 0);
      if t_d >= 2 and t_d <= v_days and t_p > v_pct then
        v_pct := t_p;
      end if;
    end loop;
  end if;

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

-- ---------- 3. Giá thấp nhất / ngày để hiện ở MÀN CHÍNH (from_day · v104) ----------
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
-- v104 (17/12/2026)
declare
  cfg jsonb;
  v_mid text := trim(coalesce(p_model, ''));
  v_pday bigint := greatest(0, coalesce(p_price_day, 0));
  v_max_days int := 90;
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

  v_p1 := coalesce((cfg->>'price_1')::bigint, 0);
  v_p1m := trim(coalesce(cfg->>'price_1_model', ''));
  v_base := case when v_p1 > 0 and (v_p1m = '' or v_p1m = v_mid) then v_p1 else v_pday end;
  v_def_on := lower(coalesce(cfg->>'def_on', '')) = 'true';

  if jsonb_typeof(cfg->'tiers') = 'array' then
    for el in select value from jsonb_array_elements(cfg->'tiers') loop
      t_d := coalesce((el->>'days')::int, 0);
      t_p := coalesce((el->>'pct')::int, 0);
      if t_d >= 2 and t_d <= v_max_days and t_p > v_max_pct then
        v_max_pct := t_p;
      end if;
    end loop;
  end if;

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

-- ---------- 4. Cập nhật realphone_catalog() thêm 'from_day' cho từng mẫu (giữ nguyên toàn bộ v101 & test) ----------
create or replace function public.realphone_catalog()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v104 (17/12/2026)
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

-- ---------- 5. Mốc an toàn cho web (settings.data.real_day_price_v = 104) ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"real_day_price_v": 104}'::jsonb
 where id = 1;

notify pgrst, 'reload schema';
