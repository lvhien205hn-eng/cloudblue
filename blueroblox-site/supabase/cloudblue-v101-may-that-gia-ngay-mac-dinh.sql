-- =====================================================================================================
-- CloudBlue v101 (16/12/2026) — #199 · GIÁ THEO NGÀY & GIÁ MẶC ĐỊNH MÁY THẬT (BlueReal)
--   CHỈ áp dụng cho Máy thật (real_models / realphone_*), KHÔNG đụng Cloud Phone (ĐT đám mây).
-- -----------------------------------------------------------------------------------------------------
-- Admin › Máy cho thuê › 📱 Máy thật › 📅 Giá theo ngày & Giá mặc định lưu vào settings.data.real_day_price:
--   {
--     on: true|false,
--     price_1: 0 | số nguyên > 0 (Giá 1 ngày — tuỳ chọn; 0/trống = dùng price_day của từng mẫu máy),
--     price_1_model: "" (mọi mẫu) | "<model_id>",
--     rules: [
--       { model: "" | "<model_id>", days: 1..90, price: 1..100000000 }
--     ]
--   }
--
-- Cách tính giá 1 máy cho N ngày — public._real_unit_total(p_model, p_price_day, p_days):
--   1. Nếu real_day_price.on = true:
--      a) Khớp rule riêng mẫu máy (model = p_model và days = p_days, price > 0) → trả đúng rule.price.
--      b) Khớp rule chung (model = '' và days = p_days, price > 0) → trả đúng rule.price.
--      c) Không khớp mốc ngày nào: nếu price_1 > 0 và (price_1_model = '' hoặc = p_model) → price_1 × p_days.
--   2. Mặc định: p_price_day × p_days (y như cũ).
-- Áp dụng đồng bộ cho: realphone_order (thuê mới) · realphone_renew (gia hạn) · realphone_promo_check (xem trước mã)
-- · realphone_catalog (trả thêm khoá day_price cho Web + App PC + App Android).
--
-- Chạy lại nhiều lần an toàn (idempotent). Cuối file đặt settings.data.real_day_price_v = 101 và reload PostgREST.
--
-- Kiểm sau khi chạy:
--   select data->'real_day_price_v' v from public.settings where id = 1; -- 101
--   select public.realphone_catalog()->'day_price';
--   select proname, position('v101' in pg_get_functiondef(oid)) > 0 ok
--     from pg_proc where pronamespace = 'public'::regnamespace
--      and proname in ('_real_day_price_cfg','_real_unit_total','realphone_catalog','realphone_order','realphone_renew','realphone_promo_check')
--    order by 1; -- 6 dòng đều true
-- =====================================================================================================

-- ---------- 1. Hàm nội bộ đọc & chuẩn hoá cấu hình giá theo ngày máy thật ----------
create or replace function public._real_day_price_cfg()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v101 (16/12/2026)
declare
  raw jsonb;
  v_on boolean := false;
  v_p1 bigint := 0;
  v_p1m text := '';
  v_rules jsonb := '[]'::jsonb;
  el jsonb;
  r_m text;
  r_d int;
  r_p bigint;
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

  if jsonb_typeof(raw->'rules') = 'array' then
    for el in select value from jsonb_array_elements(raw->'rules') limit 20 loop
      if jsonb_typeof(el) <> 'object' then continue; end if;
      if not (coalesce(el->>'days', '') ~ '^[0-9]{1,3}$' and coalesce(el->>'price', '') ~ '^[0-9]{1,9}$') then
        continue;
      end if;
      r_d := (el->>'days')::int;
      r_p := (el->>'price')::bigint;
      r_m := left(trim(coalesce(el->>'model', '')), 40);
      if r_d between 1 and 90 and r_p between 1 and 100000000 then
        v_rules := v_rules || jsonb_build_array(jsonb_build_object('model', r_m, 'days', r_d, 'price', r_p));
      end if;
    end loop;
  end if;

  if v_p1 <= 0 and jsonb_array_length(v_rules) = 0 then
    return jsonb_build_object('on', false);
  end if;

  return jsonb_build_object(
    'on', true,
    'price_1', v_p1,
    'price_1_model', v_p1m,
    'rules', v_rules
  );
end $function$;

revoke all on function public._real_day_price_cfg() from public;
revoke all on function public._real_day_price_cfg() from anon, authenticated;

-- ---------- 2. Tính giá 1 máy thật cho p_days ngày (áp giá mặc định khi khớp ngày đã nhập) ----------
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
-- v101 (16/12/2026)
declare
  cfg jsonb;
  v_mid text := trim(coalesce(p_model, ''));
  v_days int := greatest(1, coalesce(p_days, 1));
  v_pday bigint := greatest(0, coalesce(p_price_day, 0));
  v_p1 bigint := 0;
  v_p1m text := '';
  v_hit bigint := null;
  v_glob bigint := null;
  el jsonb;
  r_m text;
  r_d int;
  r_p bigint;
begin
  cfg := public._real_day_price_cfg();
  if coalesce(cfg->>'on', '') = 'true' then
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

    if v_hit is not null then
      return v_hit;
    end if;
    if v_glob is not null then
      return v_glob;
    end if;

    v_p1 := coalesce((cfg->>'price_1')::bigint, 0);
    v_p1m := trim(coalesce(cfg->>'price_1_model', ''));
    if v_p1 > 0 and (v_p1m = '' or v_p1m = v_mid) then
      v_pday := v_p1;
    end if;
  end if;

  return v_pday * v_days;
end $function$;

revoke all on function public._real_unit_total(text, bigint, integer) from public;
revoke all on function public._real_unit_total(text, bigint, integer) from anon, authenticated;

-- ---------- 3. Cập nhật realphone_catalog() thêm khoá "day_price" (giữ nguyên toàn bộ v99 "test") ----------
create or replace function public.realphone_catalog()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v101 (16/12/2026)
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
        'res', m.res, 'price_day', m.price_day, 'note', m.note,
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

-- ---------- 4. Vá an toàn realphone_order / realphone_renew / realphone_promo_check (chỉ đổi dòng tính base) ----------
do $v101$
declare
  d text;
  n text;
  r_oid oid;
begin
  -- 4a. realphone_order
  select oid into r_oid
    from pg_proc
   where pronamespace = 'public'::regnamespace and proname = 'realphone_order'
   limit 1;
  if r_oid is null then
    raise exception 'v101: không tìm thấy hàm public.realphone_order';
  end if;
  d := pg_get_functiondef(r_oid);
  if position('v101' in d) = 0 then
    n := regexp_replace(
      d,
      '([a-z0-9_]+)\.price_day\s*\*\s*p_days\s*\*\s*([a-z0-9_]+)',
      'public._real_unit_total(\1.id, \1.price_day, p_days) * \2 /* v101 */'
    );
    if n = d then
      raise exception 'v101: không tìm thấy biểu thức price_day * p_days * q trong realphone_order — chưa đổi gì';
    end if;
    execute n;
  end if;

  -- 4b. realphone_renew
  select oid into r_oid
    from pg_proc
   where pronamespace = 'public'::regnamespace and proname = 'realphone_renew'
   limit 1;
  if r_oid is null then
    raise exception 'v101: không tìm thấy hàm public.realphone_renew';
  end if;
  d := pg_get_functiondef(r_oid);
  if position('v101' in d) = 0 then
    n := regexp_replace(
      d,
      '([a-z0-9_]+)\.price_day\s*\*\s*p_days',
      'public._real_unit_total(\1.id, \1.price_day, p_days) /* v101 */'
    );
    if n = d then
      n := regexp_replace(
        d,
        'p_days\s*\*\s*([a-z0-9_]+)\.price_day',
        'public._real_unit_total(\1.id, \1.price_day, p_days) /* v101 */'
      );
    end if;
    if n = d then
      raise exception 'v101: không tìm thấy biểu thức price_day * p_days trong realphone_renew — chưa đổi gì';
    end if;
    execute n;
  end if;

  -- 4c. realphone_promo_check
  select oid into r_oid
    from pg_proc
   where pronamespace = 'public'::regnamespace and proname = 'realphone_promo_check'
   limit 1;
  if r_oid is not null then
    d := pg_get_functiondef(r_oid);
    if position('v101' in d) = 0 then
      n := regexp_replace(
        d,
        '([a-z0-9_]+)\.price_day\s*\*\s*least\(p_days,\s*365\)',
        'public._real_unit_total(\1.id, \1.price_day, least(p_days, 365)) /* v101 */'
      );
      if n = d then
        n := regexp_replace(
          d,
          '([a-z0-9_]+)\.price_day\s*\*\s*p_days',
          'public._real_unit_total(\1.id, \1.price_day, p_days) /* v101 */'
        );
      end if;
      if n = d then
        raise exception 'v101: không tìm thấy biểu thức price_day trong realphone_promo_check — chưa đổi gì';
      end if;
      execute n;
    end if;
  end if;
end $v101$;

-- ---------- 5. Mốc an toàn cho web (settings.data.real_day_price_v = 101) ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"real_day_price_v": 101}'::jsonb
 where id = 1;

notify pgrst, 'reload schema';
