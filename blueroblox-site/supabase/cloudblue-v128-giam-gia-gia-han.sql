-- =====================================================================================================
-- CloudBlue v128 (02/01/2027 · #172) — GIẢM GIÁ ÁP DỤNG CẢ GIA HẠN / NÂNG CẤP / MUA THÊM / GÓI TEST
--                                      + SỬA LỖI « TỰ ĐỘNG GIA HẠN » (auto_renew_tick)
-- -----------------------------------------------------------------------------------------------------
-- Thứ tự chạy: chạy SAU v126 / v127 (yêu cầu đã có _xmas_pct từ v91 và bảng auto_renew_prefs).
-- Mục đích:
--   1. Hàm phụ public._sale_apply(p_total, p_key): tính số tiền sau đợt giảm giá đang chạy
--      (làm tròn xuống đồng — khớp _qty_disc_apply / web / app). Hàng 'clone' vẫn không giảm.
--   2. Áp dụng đợt giảm giá (xmas_sale*) cho toàn bộ gia hạn / nâng cấp / mua thêm bộ nhớ / gói test:
--      - cloudphone_renew, realphone_renew, renew_vps (giữ renew_price = giá gốc tránh giảm chồng)
--      - cloudphone_upgrade, cloudphone_upgrade_quote (khớp từng đồng), cloudphone_disk_buy
--      - cloudphone_order_test, realphone_order_test
--      - px_my_renew (giữ _px_charge có cb.xmas_skip để không giảm 2 lần)
--      - pc_my_renew, vm_my_renew, vm_my_upgrade (bỏ cb.xmas_skip để buy_product tự giảm 1 lần;
--        vm_my_upgrade nhánh p_dry trả thêm price sau giảm, list_price trước giảm và sale_pct)
--      - promo_check (cp_renew / cp_upgrade / vps_renew) và realphone_promo_check (cp_renew)
--   3. Sửa public.auto_renew_tick(): bản cũ dùng coalesce(real_device, false) gây lỗi kiểu uuid/boolean
--      nên mọi lượt đều hỏng; bản mới bọc lỗi từng máy, bỏ qua máy còn pending_renew_days > 0,
--      tự tắt pref khi máy không còn, và xoá cờ cb.xmas_skip trước khi gọi hàm gia hạn.
--   4. Ghi cờ settings.data: xmas_sale_renew_v = 128, auto_renew_v = 128 để web / app biết máy chủ đã bật.
--
-- Tính an toàn:
--   - Chạy lại nhiều lần an toàn (idempotent — dùng CREATE OR REPLACE, giữ nguyên quyền gọi cũ của 15 hàm).
--   - Không sửa số dư, không sửa đơn hàng hay máy đang chạy.
--   - Cách quay lại (rollback): dán lại định nghĩa cũ của từng hàm từ bản sao lưu trước v128
--     (và xoá khoá xmas_sale_renew_v / auto_renew_v trong settings.data nếu cần).
--
-- Kiểm thử sau khi chạy:
--   Chạy blueroblox-site/supabase/cloudblue-v128-kiem-thu.sql (tự hoàn tác bằng ROLLBACK).
-- =====================================================================================================

begin;

-- ---------- 1. Hàm phụ áp dụng đợt giảm giá ----------
create or replace function public._sale_apply(p_total bigint, p_key text) returns bigint language sql stable security definer set search_path to 'public' as $function$
  -- v128: số tiền sau đợt giảm giá đang chạy (làm tròn xuống đồng — y như _qty_disc_apply / web / app)
  select case when coalesce(p_total, 0) <= 0 then coalesce(p_total, 0) else p_total * (100 - coalesce(public._xmas_pct(p_key), 0)) / 100 end
$function$;
revoke all on function public._sale_apply(bigint, text) from public, anon, authenticated;

-- ---------- 2. cloudphone_renew ----------
CREATE OR REPLACE FUNCTION public.cloudphone_renew(p_id uuid, p_days integer, p_promo text DEFAULT NULL::text, p_blue boolean DEFAULT false)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me profiles; m cloud_phones; pr cloudphone_pricing; price bigint; v_off timestamptz; base bigint; c promo_codes; v_disc bigint := 0;
        v_blue bigint := 0;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  if (cloudphone_status()->>'maint')::boolean and not is_admin() then raise exception 'MAINTENANCE'; end if;
  select * into pr from cloudphone_pricing where id = 1;
  v_off := greatest(pr.maint_off_at, (select nullif(data->>'maint_off_at', '')::timestamptz from settings where id = 1));
  select * into m from cloud_phones where id = p_id and user_id = me.id for update;
  if not found then raise exception 'NO_PHONE'; end if;
  if m.is_free then raise exception 'FREE_NO_RENEW'; end if;
  if m.locked and (m.locked_until is null or m.locked_until > now()) then raise exception 'PHONE_LOCKED'; end if;
  if m.status not in ('active', 'expired')
     or (m.status = 'expired' and m.expires_at is not null
         and now() > greatest(m.expires_at, coalesce(v_off, m.expires_at)) + interval '30 minutes') then
    raise exception 'PHONE_GONE';
  end if;
  if _cp_switching(m) then raise exception 'SWITCHING: Máy đang đổi Android — chờ máy mới tạo xong rồi gia hạn máy mới'; end if;
  if p_days is null or p_days < 1 or p_days > pr.max_days then raise exception 'BAD_DAYS'; end if;
  base := _cp_unit_base(pr, m.ram, m.cpu, p_days);
  price := _ctv_price(me.id, base);
  base := _sale_apply(base, 'cp'); price := _sale_apply(price, 'cp');                          -- v128: gia hạn cũng được đợt giảm giá (trước mã & Blue)
  if _promo_norm(p_promo) is not null then
    c := _promo_get(p_promo, me.id, 'cp_renew', base);
    v_disc := _promo_amount(c, base);
    if base - v_disc < price then price := base - v_disc; else c := null; v_disc := 0; end if;
  end if;
  if coalesce(p_blue, false) and price > 0 then v_blue := _blue_take(me.id, price); end if;     -- 💎 Blue trước, thiếu thì trừ số dư
  if me.balance < price - v_blue then raise exception 'INSUFFICIENT_BALANCE'; end if;
  update profiles set balance = balance - (price - v_blue) where id = me.id;
  if c.id is not null then perform _promo_use(c.id, me.id, 'cp_renew', base, v_disc, price, m.id::text); end if;
  update cloud_phones set pending_renew_days = pending_renew_days + p_days, updated_at = now(), paid_ram = ram, paid_cpu = cpu
  where id = m.id returning * into m;
  insert into cp_sales(user_id, phone_id, kind, android, ram, cpu, days, amount, blue, base, promo)
  values (me.id, m.id, 'renew', m.android, m.ram, m.cpu, p_days, price - v_blue, v_blue, base, case when c.id is not null then c.code end);
  if v_blue > 0 then
    perform _blue_add(me.id, -v_blue, 'spend', 'cpr:' || m.id || ':' || floor(extract(epoch from clock_timestamp()) * 1000)::bigint,
                      'Gia hạn ' || left(m.name, 30) || ' +' || p_days || ' ngày');
  end if;
  return m;
end $function$
;

-- ---------- 3. realphone_renew ----------
CREATE OR REPLACE FUNCTION public.realphone_renew(p_id uuid, p_days integer, p_promo text DEFAULT NULL::text, p_blue boolean DEFAULT false)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me profiles; m cloud_phones; md real_models; base bigint; price bigint; c promo_codes; v_disc bigint := 0; v_blue bigint := 0;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  if _real_maint() and not is_admin() then raise exception 'MAINTENANCE'; end if;
  select * into m from cloud_phones where id = p_id and user_id = me.id for update;
  if not found then raise exception 'NO_PHONE'; end if;
  if m.real_device is null then raise exception 'REAL_NOT_REAL: Đây là ĐT đám mây — gia hạn bằng nút Gia hạn thường'; end if;
  if m.locked and (m.locked_until is null or m.locked_until > now()) then raise exception 'PHONE_LOCKED'; end if;
  if m.status not in ('active', 'expired')
     or (m.status = 'expired' and m.expires_at is not null and now() > m.expires_at + interval '30 minutes') then
    raise exception 'PHONE_GONE';
  end if;
  select * into md from real_models where id = m.real_model;
  if not found or md.price_day <= 0 then raise exception 'REAL_NO_PRICE: Mẫu máy này tạm ngừng gia hạn — nhắn shop'; end if;
  if p_days is null or p_days < 1 or p_days > _real_max_days() then raise exception 'BAD_DAYS'; end if;
  base := public._real_unit_total(md.id, md.price_day, p_days) /* v101 */;
  price := _rp_ctv(me.id, base);
  base := _sale_apply(base, 'real'); price := _sale_apply(price, 'real');                      -- v128: gia hạn cũng được đợt giảm giá (trước mã & Blue)
  if _promo_norm(p_promo) is not null then
    c := _promo_get(p_promo, me.id, 'cp_renew', base);
    v_disc := _promo_amount(c, base);
    if base - v_disc < price then price := base - v_disc; else c := null; v_disc := 0; end if;
  end if;
  if coalesce(p_blue, false) and price > 0 then v_blue := _blue_take(me.id, price); end if;     -- 💎 Blue trước, thiếu thì trừ số dư (như ĐT đám mây)
  if me.balance < price - v_blue then raise exception 'INSUFFICIENT_BALANCE'; end if;
  update profiles set balance = balance - (price - v_blue) where id = me.id;
  if c.id is not null then perform _promo_use(c.id, me.id, 'cp_renew', base, v_disc, price, m.id::text); end if;
  perform set_config('cb.real_ok', '1', true);
  update cloud_phones set pending_renew_days = coalesce(pending_renew_days, 0) + p_days, updated_at = now()
   where id = m.id returning * into m;
  insert into cp_sales(user_id, phone_id, kind, android, ram, cpu, days, amount, blue, base, promo)
  values (me.id, m.id, 'renew', m.android, m.ram, m.cpu, p_days, price - v_blue, v_blue, base, case when c.id is not null then c.code end);
  if v_blue > 0 then
    perform _blue_add(me.id, -v_blue, 'spend', 'rpr:' || m.id || ':' || floor(extract(epoch from clock_timestamp()) * 1000)::bigint,
                      'Gia hạn ' || left(m.name, 30) || ' +' || p_days || ' ngày');
  end if;
  perform set_config('cb.real_ok', '', true);
  return m;
end $function$
;

-- ---------- 4. renew_vps ----------
CREATE OR REPLACE FUNCTION public.renew_vps(p_machine uuid, p_days integer, p_promo text DEFAULT NULL::text)
 RETURNS vps_machines
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me profiles; m vps_machines; p products; base bigint; v_list bigint; v_price bigint; v_base timestamptz; v_exp timestamptz; o orders;
        c promo_codes; v_disc bigint := 0;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  select * into m from vps_machines where id = p_machine and user_id = me.id for update;
  if not found then raise exception 'NO_MACHINE'; end if;
  if p_days is null or p_days < 1 then raise exception 'BAD_PLAN'; end if;

  select * into p from products where id = m.product_id;
  if found then base := _vps_price(p, p_days);
  else base := m.renew_price; if p_days <> coalesce(m.plan_days, p_days) then raise exception 'BAD_PLAN'; end if; end if;
  if base is null then raise exception 'BAD_PLAN'; end if;
  v_price := _ctv_price(me.id, base);                                           -- giá cộng tác viên
  v_list := base; base := _sale_apply(base, 'prod:' || coalesce(m.product_id::text, '')); v_price := _sale_apply(v_price, 'prod:' || coalesce(m.product_id::text, ''));  -- v128: gia hạn VPS cũng được đợt giảm giá
  if _promo_norm(p_promo) is not null then
    c := _promo_get(p_promo, me.id, 'vps_renew', base);
    v_disc := _promo_amount(c, base);
    if base - v_disc < v_price then v_price := base - v_disc; else c := null; v_disc := 0; end if;
  end if;
  if me.balance < v_price then raise exception 'INSUFFICIENT_BALANCE'; end if;

  v_base := greatest(now(), m.expires_at);
  v_exp := v_base + make_interval(days => p_days);
  update profiles set balance = balance - v_price where id = me.id;
  -- renew_price = GIÁ GỐC (trước CTV / mã) → lần gia hạn sau không bị giảm chồng
  update vps_machines set expires_at = v_exp, plan_days = p_days, renew_price = v_list, status = 'active',
         notified_warn = false, notified_exp = false where id = m.id returning * into m;
  insert into orders(user_id, product_id, product_name, qty, total, items, status, days, delivered_at)
  values (me.id, m.product_id, m.product_name || ' · gia hạn ' || p_days || ' ngày', 1, v_price,
          '🖥 ' || m.machine_name || ' | Gia hạn +' || p_days || ' ngày → ' || to_char(v_exp at time zone 'Asia/Ho_Chi_Minh', 'DD/MM/YYYY HH24:MI'),
          'done', p_days, now()) returning * into o;
  if c.id is not null then perform _promo_use(c.id, me.id, 'vps_renew', base, v_disc, v_price, o.id::text); end if;
  return m;
end $function$
;

-- ---------- 5. cloudphone_upgrade ----------
CREATE OR REPLACE FUNCTION public.cloudphone_upgrade(p_id uuid, p_ram integer, p_cpu integer, p_promo text DEFAULT NULL::text)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me profiles; m cloud_phones; pr cloudphone_pricing; nd cloud_nodes; price bigint; base bigint; c promo_codes; v_disc bigint := 0;
        o_ram int; o_cpu int;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  if (cloudphone_status()->>'maint')::boolean and not is_admin() then raise exception 'MAINTENANCE'; end if;
  select * into pr from cloudphone_pricing where id = 1;
  select * into m from cloud_phones where id = p_id and user_id = me.id for update;
  if not found then raise exception 'NO_PHONE'; end if;
  if m.locked and (m.locked_until is null or m.locked_until > now()) then raise exception 'PHONE_LOCKED'; end if;
  if m.status <> 'active' or m.expires_at is null or m.expires_at <= now() then raise exception 'PHONE_NOT_ACTIVE'; end if;
  if m.is_free then raise exception 'FREE_NO_UPGRADE'; end if;
  if _cp_switching(m) then raise exception 'SWITCHING: Máy đang đổi Android — chờ máy mới tạo xong rồi nâng cấp máy mới'; end if;
  if m.pending_ram is not null or m.pending_cpu is not null then raise exception 'UPGRADE_PENDING'; end if;
  if p_ram is null or p_cpu is null or p_ram < m.ram or p_cpu < m.cpu or (p_ram = m.ram and p_cpu = m.cpu) then raise exception 'BAD_UPGRADE'; end if;
  if p_ram > _and_max(pr, m.android, 'ram') or p_cpu > _and_max(pr, m.android, 'cpu') then raise exception 'BAD_UPGRADE'; end if;
  if m.node is not null then
    select * into nd from cloud_nodes where id = m.node;
    if found and ((p_ram - m.ram) > greatest(coalesce(nd.cap_ram, 0) - coalesce(nd.alloc_ram, 0), 0)
              or (p_cpu - m.cpu) > greatest(coalesce(nd.cap_cpu, 0) - coalesce(nd.alloc_cpu, 0), 0)) then
      raise exception 'OUT_OF_CAPACITY';
    end if;
  end if;
  base := _cp_upg_base(pr, m, p_ram, p_cpu);
  price := _ctv_price(me.id, base);
  base := _sale_apply(base, 'cp'); price := _sale_apply(price, 'cp');                          -- v128: nâng cấp cũng được đợt giảm giá (trước mã)
  if _promo_norm(p_promo) is not null then
    c := _promo_get(p_promo, me.id, 'cp_upgrade', base);
    v_disc := _promo_amount(c, base);
    if base - v_disc < price then price := base - v_disc; else c := null; v_disc := 0; end if;
  end if;
  if me.balance < price then raise exception 'INSUFFICIENT_BALANCE'; end if;
  o_ram := m.ram; o_cpu := m.cpu;
  update profiles set balance = balance - price where id = me.id;
  if c.id is not null then perform _promo_use(c.id, me.id, 'cp_upgrade', base, v_disc, price, m.id::text); end if;
  update cloud_phones set pending_ram = p_ram, pending_cpu = p_cpu, paid = coalesce(paid, 0) + price, updated_at = now()
  where id = m.id returning * into m;
  insert into cp_sales(user_id, phone_id, kind, android, ram, cpu, amount, base, promo, note)
  values (me.id, m.id, 'upgrade', m.android, p_ram, p_cpu, price, base, case when c.id is not null then c.code end,
          'từ ' || o_ram || 'GB · ' || o_cpu || ' nhân');
  return m;
end $function$
;

-- ---------- 6. cloudphone_upgrade_quote ----------
CREATE OR REPLACE FUNCTION public.cloudphone_upgrade_quote(p_id uuid, p_ram integer, p_cpu integer)
 RETURNS bigint
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare m cloud_phones; pr cloudphone_pricing; left_days numeric;
begin
  select * into m from cloud_phones where id = p_id and user_id = auth.uid();
  if not found then raise exception 'NO_PHONE'; end if;
  select * into pr from cloudphone_pricing where id = 1;
  left_days := greatest(0, extract(epoch from (m.expires_at - now())) / 86400.0);
  return _sale_apply(ceil(_ctv_price(auth.uid(), round(((greatest(p_ram - m.ram, 0)::numeric * pr.price_ram_gb_day)
               + (greatest(p_cpu - m.cpu, 0)::numeric * pr.price_cpu_day)) * left_days)::bigint))::bigint, 'cp');  -- v128
end $function$
;

-- ---------- 7. cloudphone_disk_buy ----------
CREATE OR REPLACE FUNCTION public.cloudphone_disk_buy(p_id uuid, p_gb integer)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me profiles; m cloud_phones; pr cloudphone_pricing; nd cloud_nodes; pk jsonb; base bigint; price bigint; tgt int; cur int;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  if (cloudphone_status()->>'maint')::boolean and not is_admin() then raise exception 'MAINTENANCE'; end if;
  select * into pr from cloudphone_pricing where id = 1;
  if not coalesce(pr.disk_shop_on, false) then raise exception 'DISK_SHOP_OFF'; end if;
  select * into m from cloud_phones where id = p_id and user_id = me.id for update;
  if not found then raise exception 'NO_PHONE'; end if;
  if m.locked and (m.locked_until is null or m.locked_until > now()) then raise exception 'PHONE_LOCKED'; end if;
  if m.status <> 'active' or m.expires_at is null or m.expires_at <= now() then raise exception 'PHONE_NOT_ACTIVE'; end if;
  if m.is_free then raise exception 'FREE_NO_UPGRADE'; end if;
  if _cp_switching(m) then raise exception 'SWITCHING: Máy đang đổi Android — chờ máy mới tạo xong rồi mua thêm bộ nhớ cho máy mới'; end if;
  if m.pending_disk is not null then raise exception 'DISK_PENDING'; end if;
  select * into nd from cloud_nodes where id = m.node;
  if not found or lower(coalesce(nd.engine, '')) <> 'mumu' then raise exception 'DISK_NOT_SUPPORTED'; end if;
  select x into pk from jsonb_array_elements(case when jsonb_typeof(pr.disk_pkgs) = 'array' then pr.disk_pkgs else '[]'::jsonb end) x
   where jsonb_typeof(x) = 'object' and coalesce(x->>'gb', '') ~ '^\d{1,3}$' and (x->>'gb')::int = p_gb and coalesce(x->>'price', '') ~ '^\d{1,10}$'
   limit 1;
  if pk is null or coalesce(p_gb, 0) < 1 or (pk->>'price')::bigint <= 0 then raise exception 'BAD_DISK_PKG'; end if;
  base := (pk->>'price')::bigint;
  cur := coalesce(m.disk_gb, 0);
  tgt := greatest(_disk_free(pr, m.ram) + coalesce(m.disk_extra, 0) + p_gb, cur + p_gb);   -- luôn thêm đủ số GB khách mua
  if tgt > coalesce(pr.disk_max_gb, 64) then raise exception 'DISK_MAX: Máy này tối đa % GB bộ nhớ', coalesce(pr.disk_max_gb, 64); end if;
  price := _ctv_price(me.id, base);
  base := _sale_apply(base, 'cp'); price := _sale_apply(price, 'cp');                          -- v128: mua thêm bộ nhớ cũng được đợt giảm giá
  if me.balance < price then raise exception 'INSUFFICIENT_BALANCE'; end if;
  update profiles set balance = balance - price where id = me.id;
  update cloud_phones set disk_extra = coalesce(disk_extra, 0) + p_gb, pending_disk = tgt, pending_disk_paid = price, pending_disk_add = p_gb,
                          disk_note = null, paid = coalesce(paid, 0) + price, updated_at = now()
   where id = m.id returning * into m;
  insert into cp_sales(user_id, phone_id, kind, android, ram, cpu, amount, base, note)
  values (me.id, m.id, 'disk', m.android, m.ram, m.cpu, price, base,
          '+' || p_gb || 'GB bộ nhớ → ' || tgt || 'GB' || case when cur > 0 then ' (từ ' || cur || 'GB)' else '' end);
  return m;
end $function$
;

-- ---------- 8. cloudphone_order_test ----------
CREATE OR REPLACE FUNCTION public.cloudphone_order_test(p_android text DEFAULT NULL::text, p_res text DEFAULT '720x1280'::text, p_fps integer DEFAULT 30, p_name text DEFAULT NULL::text)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare t jsonb; me profiles; pr cloudphone_pricing; st json; row cloud_phones;
        v_android text; v_days int; v_price bigint; v_ram int; v_cpu int; v_per int; v_used int; v_since timestamptz;
        v_res text; w int; h int; v_fps int;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid() for update;                 -- khoá tài khoản: 2 đơn cùng lúc phải xếp hàng
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;

  t := _cp_test_cfg();
  if coalesce(t->>'on', '') <> 'true' and not is_admin() then raise exception 'TEST_OFF'; end if;
  v_days  := case when coalesce(t->>'days', '')  ~ '^[0-9]{1,3}$'  then (t->>'days')::int end;
  v_price := case when coalesce(t->>'price', '') ~ '^[0-9]{1,10}$' then (t->>'price')::bigint end;
  v_ram   := case when coalesce(t->>'ram', '')   ~ '^[0-9]{1,3}$'  then (t->>'ram')::int end;
  v_cpu   := case when coalesce(t->>'cpu', '')   ~ '^[0-9]{1,3}$'  then (t->>'cpu')::int end;
  v_per   := case when coalesce(t->>'per_user', '') ~ '^[0-9]{1,4}$' then (t->>'per_user')::int else 1 end;
  if v_days is null or v_days < 1 or v_days > 365 or v_price is null or v_ram is null or v_cpu is null then raise exception 'TEST_BAD'; end if;
  if v_price = 0 and v_per = 0 then v_per := 1; end if;                              -- gói 0đ không cho mua vô hạn
  v_since := case when coalesce(t->>'since', '') ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then (t->>'since')::timestamptz end;

  select * into pr from cloudphone_pricing where id = 1;
  v_android := nullif(trim(coalesce(t->>'android', '')), '');                        -- admin đặt sẵn bản Android → chỉ bản đó
  if v_android is null then v_android := coalesce(nullif(trim(p_android), ''), '9'); end if;
  if not (v_android = any(string_to_array(replace(coalesce(pr.android_versions, '9'), ' ', ''), ','))) then raise exception 'BAD_ANDROID'; end if;
  st := cloudphone_status(v_android);
  if (st->>'maint')::boolean and not is_admin() then raise exception 'MAINTENANCE'; end if;
  if not (st->>'online')::boolean then raise exception 'SERVER_OFFLINE'; end if;
  if coalesce(pr.max_per_user, 0) > 0 and not is_admin() then
    select count(*) into v_used from cloud_phones
    where user_id = me.id and status in ('pending', 'creating', 'active', 'expired', 'cancelling');
    if v_used + 1 > pr.max_per_user then raise exception 'MAX_PER_USER'; end if;
  end if;
  if v_per > 0 and not is_admin() then
    select count(*) into v_used from cloud_phones
    where user_id = me.id and test_pkg and created_at >= coalesce(v_since, '-infinity'::timestamptz);
    if v_used >= v_per then raise exception 'TEST_USED'; end if;
  end if;
  if v_ram > (st->>'free_ram')::numeric or v_cpu > (st->>'free_cpu')::numeric then raise exception 'OUT_OF_CAPACITY'; end if;

  select * into pr from cloudphone_pricing where id = 1 for update;
  if pr.stock is not null and pr.stock < 1 and not is_admin() then raise exception 'OUT_OF_STOCK'; end if;
  if v_ram < pr.min_ram or v_ram > _and_max(pr, v_android, 'ram') then raise exception 'BAD_RAM'; end if;
  if v_cpu < pr.min_cpu or v_cpu > _and_max(pr, v_android, 'cpu') then raise exception 'BAD_CPU'; end if;
  v_fps := coalesce(p_fps, 30);
  if v_fps < pr.min_fps or v_fps > pr.max_fps then raise exception 'BAD_FPS'; end if;
  if v_fps > 60 and v_cpu < 4 then raise exception 'FPS_TOO_HIGH'; end if;
  v_res := lower(regexp_replace(coalesce(p_res, ''), '\s', '', 'g'));
  if v_res = '' then v_res := '720x1280'; end if;
  if v_res !~ '^[0-9]{3,4}x[0-9]{3,4}$' then raise exception 'BAD_RES'; end if;
  w := split_part(v_res, 'x', 1)::int; h := split_part(v_res, 'x', 2)::int;
  if w < 320 or h < 320 or w > 4096 or h > 4096 then raise exception 'BAD_RES'; end if;

  v_price := _sale_apply(v_price, 'cp');  -- v128
  if me.balance < v_price then raise exception 'INSUFFICIENT_BALANCE'; end if;
  update profiles set balance = balance - v_price where id = me.id;
  if pr.stock is not null then update cloudphone_pricing set stock = greatest(stock - 1, 0) where id = 1; end if;
  insert into cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, promo_red, test_pkg)
  values (me.id, left(coalesce(nullif(trim(p_name), ''), 'Máy test ' || v_ram || 'GB'), 34),
          v_ram, v_cpu, v_res, v_fps, v_days, 'pending', v_price, 0, v_android, false, null, true)
  returning * into row;
  return row;
end $function$
;

-- ---------- 9. realphone_order_test ----------
CREATE OR REPLACE FUNCTION public.realphone_order_test(p_model text, p_name text DEFAULT NULL::text)
 RETURNS cloud_phones
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  me public.profiles;
  md public.real_models;
  d public.real_devices;
  nw public.cloud_phones;
  t jsonb;
  v_adm boolean := false;
  v_hours int;
  v_price bigint;
  v_min_topup bigint;
  v_per int;
  v_model text;
  v_since timestamptz;
  v_topup bigint := 0;
  v_used int := 0;
  nm text;
begin
  perform public._app_gate();
  select * into me from public.profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;

  v_adm := public.is_admin();
  if public._real_maint() and not v_adm then raise exception 'MAINTENANCE'; end if;
  if coalesce(lower((select data ->> 'real_on' from public.settings where id = 1)), '') = 'false' and not v_adm then
    raise exception 'REAL_OFF: Tạm ngừng cho thuê máy thật — quay lại sau';
  end if;

  t := public._real_test_cfg();
  if coalesce(t->>'on', '') <> 'true' and not v_adm then
    raise exception 'REAL_TEST_OFF: Bán thử máy thật hiện đang tắt.';
  end if;

  v_hours     := case when coalesce(t->>'hours', '')     ~ '^[0-9]{1,3}$'  then (t->>'hours')::int end;
  v_price     := case when coalesce(t->>'price', '')     ~ '^[0-9]{1,10}$' then (t->>'price')::bigint end;
  v_min_topup := case when coalesce(t->>'min_topup', '') ~ '^[0-9]{1,12}$' then (t->>'min_topup')::bigint else 100000 end;
  v_per       := case when coalesce(t->>'per_user', '')  ~ '^[0-9]{1,3}$'  then (t->>'per_user')::int else 1 end;
  v_model     := trim(coalesce(t->>'model', ''));
  v_since     := case when coalesce(t->>'since', '')     ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then (t->>'since')::timestamptz end;

  if v_hours is null or v_hours < 1 or v_hours > 72
     or v_price is null or v_price < 0
     or v_min_topup is null or v_min_topup < 0
     or v_per is null or v_per < 1 or v_per > 10 then
    raise exception 'REAL_TEST_BAD: Cấu hình bán thử máy thật chưa hợp lệ — vui lòng báo admin.';
  end if;

  if v_model <> '' and coalesce(trim(p_model), '') <> v_model and not v_adm then
    raise exception 'REAL_TEST_MODEL: Mẫu máy này không áp dụng cho gói thuê thử.';
  end if;

  select * into md from public.real_models where id = trim(coalesce(p_model, '')) and active;
  if not found then raise exception 'REAL_NO_MODEL: Không có mẫu máy này'; end if;

  if not v_adm then
    if v_min_topup > 0 then
      select coalesce(sum(tp.amount), 0)::bigint into v_topup
        from public.topups tp
       where tp.user_id = me.id and tp.status = 'done';
      if v_topup < v_min_topup then
        raise exception 'REAL_TEST_TOPUP: Tài khoản cần nạp tổng từ %đ để thuê thử máy thật.', v_min_topup;
      end if;
    end if;

    select count(*)::int into v_used
      from public.cloud_phones cp
     where cp.user_id = me.id
       and cp.real_test = true
       and cp.status <> 'error'
       and cp.created_at >= coalesce(v_since, '-infinity'::timestamptz);
    if v_used >= v_per then
      raise exception 'REAL_TEST_USED: Bạn đã dùng hết lượt thuê thử máy thật — thuê giá thường để dùng tiếp.';
    end if;
  end if;

  select x.* into d
    from public.real_devices x
   where x.model_id = md.id
     and x.status = 'ready'
     and x.phone_id is null
     and x.node is not null
     and x.serial is not null
     and x.last_seen > now() - interval '3 minutes'
   order by coalesce(x.ended_at, x.created_at), x.created_at
   limit 1
   for update skip locked;
  if not found then
    raise exception 'REAL_OUT: % đang hết máy — chọn mẫu khác hoặc quay lại sau ít phút', md.name;
  end if;

  v_price := public._sale_apply(v_price, 'real');  -- v128
  if v_price > 0 then
    if me.balance < v_price then raise exception 'INSUFFICIENT_BALANCE'; end if;
    update public.profiles set balance = balance - v_price where id = me.id;
  end if;

  nm := left(coalesce(nullif(trim(p_name), ''), md.name || ' (Thử)'), 40);
  perform set_config('cb.real_ok', '1', true);
  insert into public.cloud_phones(
    user_id, name, ram, cpu, res, fps, days, status, paid, android, is_free,
    node, real_device, real_model, real_test, trial_hours
  )
  values (
    me.id, nm, md.ram, md.cpu, md.res, 60, 1, 'pending', v_price, md.android, false,
    d.node, d.id, md.id, true, v_hours
  )
  returning * into nw;

  update public.real_devices
     set status = 'rented', phone_id = nw.id, ended_at = null, updated_at = now()
   where id = d.id;

  insert into public.cp_sales(user_id, phone_id, kind, android, ram, cpu, days, amount, blue, base, promo)
  values (me.id, nw.id, 'new', md.android, md.ram, md.cpu, 1, v_price, 0, v_price, null);

  perform set_config('cb.real_ok', '', true);
  return nw;
end $function$
;

-- ---------- 10. px_my_renew ----------
CREATE OR REPLACE FUNCTION public.px_my_renew(p_id bigint, p_days integer, p_promo text DEFAULT NULL::text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; p px_proxies; unit_p bigint; o orders;
begin
  if auth.uid() is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into s from px_settings where id = 1;
  select * into p from px_proxies where id = p_id and user_id = auth.uid() for update;
  if p.id is null or p.status <> 'active' or p.expires_at <= now() - make_interval(hours => s.grace_h) then raise exception 'NOT_FOUND'; end if;
  if p.locked_at is not null then raise exception 'LOCKED'; end if;
  if p_days is null or p_days not between 1 and 365 then raise exception 'BAD_PLAN'; end if;
  unit_p := _px_price(s, p.kind, p.share, p_days);
  if unit_p is null then raise exception 'BAD_PLAN'; end if;
  if not _pc_rl('pxbuy:' || auth.uid()::text, 20, 3600) then raise exception 'SLOW_DOWN'; end if;
  o := _px_charge('Gia hạn ' || _px_name(p.kind, p.share) || ' (' || p.username || ')', p_days, greatest(1000, _sale_apply(unit_p, 'px')), p_promo);  -- v128
  update px_proxies set expires_at = greatest(expires_at, now()) + make_interval(days => p_days), price = price + unit_p where id = p.id returning * into p;
  update orders set status = 'done', items = 'Đã gia hạn proxy ' || p.username || ' tới ' || to_char(p.expires_at at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI DD/MM/YYYY') where id = o.id and status = 'pending';
  return jsonb_build_object('ok', true, 'id', p.id, 'until', p.expires_at, 'order', o.id, 'total', o.total);
end $function$
;

-- ---------- 11a. pc_my_renew ----------
CREATE OR REPLACE FUNCTION public.pc_my_renew(p_pc uuid, p_days integer, p_promo text DEFAULT NULL::text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare r pc_rentals; m pc_machines; s pc_settings; o orders; t_end timestamptz; was_off boolean;
begin
  -- v128: gia hạn / nâng cấp cũng được đợt giảm giá (buy_product tự trừ 1 lần)
  if auth.uid() is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into s from pc_settings where id = 1;
  if s.sell_product is null then raise exception 'NOT_AUTO'; end if;
  select * into r from pc_rentals where pc_id = p_pc and user_id = auth.uid() and state = 'active' for update;
  if r.id is null then raise exception 'NOT_ALLOWED'; end if;
  if p_days is null or p_days < 1 then raise exception 'BAD_PLAN'; end if;
  select * into o from buy_product(s.sell_product, 1, p_days, p_promo);
  update products set manual_stock = manual_stock + 1 where id = s.sell_product and manual;     -- gia hạn không lấy máy mới → trả lại 1 suất
  select * into m from pc_machines where id = p_pc for update;
  was_off := m.rent_off_at is not null;
  t_end := greatest(coalesce(m.rent_until, now()), now()) + make_interval(days => p_days);
  update pc_machines set rent_until = t_end, rent_set_at = now(), rent_warned = null, rent_ended = null, rent_off_at = null, off_alerted = null,
         status = case when approved and status in ('ready', 'rented') then 'rented' else status end where id = m.id;
  update pc_rentals set until = t_end, days = days + p_days where id = r.id;
  begin perform _deliver(o.id, 'Gia hạn máy PC ' || m.name || ' thêm ' || p_days || ' ngày. Hết hạn mới: ' || _pc_vn(t_end));
  exception when others then raise warning 'giao đơn gia hạn lỗi: %', sqlerrm;
  end;
  if was_off then
    perform _alert('warn', 'pc_renew_on', auth.uid(), '🔌 Khách đã GIA HẠN máy PC ' || _pc_label(m) || ' (máy đã tự tắt lúc hết hạn) — bật máy lên giúp khách.',
                   jsonb_build_object('pc', m.id, 'until', t_end), 'pc_renew_on:' || m.id || ':' || floor(extract(epoch from t_end))::bigint);
  end if;
  return jsonb_build_object('ok', true, 'until', t_end, 'was_off', was_off, 'order', o.id, 'total', o.total);
end $function$
;

-- ---------- 11b. vm_my_renew ----------
CREATE OR REPLACE FUNCTION public.vm_my_renew(p_id bigint, p_days integer, p_promo text DEFAULT NULL::text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
-- [v61-ofree]
declare s vm_settings; v vm_vps; p vm_plans; o orders; t_end timestamptz; price bigint;
begin
  -- v128: gia hạn / nâng cấp cũng được đợt giảm giá (buy_product tự trừ 1 lần)
  v := _vm_mine(p_id);
  if v.user_id is distinct from auth.uid() then raise exception 'NOT_ALLOWED'; end if;      -- gia hạn trừ tiền của chính khách
  if p_days is null or p_days < 1 then raise exception 'BAD_PLAN'; end if;
  if v.started_at is null then raise exception 'BUSY'; end if;
  select * into s from vm_settings where id = 1;
  price := _vm_quote(v.plan, v.cores, v.ram_mb, v.disk_gb, p_days);
  if price is null then raise exception 'BAD_PLAN'; end if;
  select * into p from vm_plans where id = v.plan and v.plan <> 'custom';
  if p.id is not null and p.product_id is not null and p.cores = v.cores and p.ram_mb = v.ram_mb
     and v.disk_gb >= p.disk_gb and v.disk_gb <= greatest(p.disk_gb, coalesce(p.disk_free_gb, s.disk_free_gb)) then
    select * into o from buy_product(p.product_id, 1, p_days, p_promo);                      -- gói (ổ trong mức miễn phí): như v56
    update products set manual_stock = manual_stock + 1 where id = p.product_id and manual;  -- gia hạn không lấy thêm chỗ
  else
    o := _vm_charge('Gia hạn VPS-' || v.id || ' (' || v.cores || ' vCPU · ' || (case when v.ram_mb % 1024 = 0 then (v.ram_mb / 1024)::text else round(v.ram_mb / 1024.0, 1)::text end)
                    || ' GB RAM · ' || v.disk_gb || ' GB)', p_days, price, p_promo);
  end if;
  t_end := greatest(coalesce(v.expires_at, now()), now()) + make_interval(days => p_days);
  update vm_vps set expires_at = t_end, days = days + p_days, want = case when want = 'stopped' and end_why = 'expired' then 'running' else want end,
         end_why = case when end_why = 'expired' then null else end_why end, updated_at = now() where id = v.id;
  update pc_machines set rent_until = t_end, rent_set_at = now(), rent_warned = null, rent_ended = null, rent_off_at = null, off_alerted = null, rent_lock_at = null where id = v.pc_id;
  if coalesce(o.total, 0) > 0 then
    begin insert into vm_rev_pay(order_id, vps_id, host, kind, amount, paid_at, start_at, end_at)
          values (o.id, v.id, v.host, 'renew', o.total, now(), t_end - make_interval(days => p_days), t_end) on conflict (order_id) do nothing;
    exception when others then raise warning 'doanh thu VPS: bo qua (%)', sqlerrm;
    end;
  end if;
  begin perform _deliver(o.id, 'Gia hạn VPS-' || v.id || ' thêm ' || p_days || ' ngày. Hết hạn mới: ' || _pc_vn(t_end));
  exception when others then raise warning 'giao đơn gia hạn VPS lỗi: %', sqlerrm;
  end;
  return jsonb_build_object('ok', true, 'until', t_end, 'order', o.id, 'total', o.total);
end $function$
;

-- ---------- 11c + 12. vm_my_upgrade ----------
CREATE OR REPLACE FUNCTION public.vm_my_upgrade(p_id bigint, p_cores integer, p_ram_gb integer, p_disk_gb integer, p_promo text DEFAULT NULL::text, p_dry boolean DEFAULT false)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
-- [v61-ofree]
declare v vm_vps; s vm_settings; h vm_hosts; u jsonb; o orders; adm boolean := coalesce(is_admin(), false); ram int; dm numeric; left_d int; price bigint; np text; restart boolean; fr int;
begin
  -- v128: gia hạn / nâng cấp cũng được đợt giảm giá (buy_product tự trừ 1 lần)
  v := _vm_mine(p_id);
  select * into s from vm_settings where id = 1;
  if not s.upgrade_on and not adm then raise exception 'NOT_OPEN'; end if;
  if _vm_maint() and not adm then raise exception 'MAINT'; end if;
  if v.user_id is distinct from auth.uid() then raise exception 'NOT_ALLOWED'; end if;       -- nâng cấp trừ tiền của chính khách (admin đổi cấu hình: nút Đổi cấu hình trong Quản trị)
  if v.started_at is null or v.inst_done < v.inst_gen or v.cfg_done < v.cfg_gen or v.status not in ('running', 'stopped') then raise exception 'BUSY'; end if;
  if v.expires_at is null or v.expires_at <= now() then raise exception 'EXPIRED'; end if;
  if p_cores is null or p_ram_gb is null or p_disk_gb is null then raise exception 'BAD_CONFIG'; end if;
  ram := p_ram_gb * 1024;
  fr := _vm_free(v.plan, v.cores, v.ram_mb);
  if p_cores < v.cores or ram < v.ram_mb or p_disk_gb < v.disk_gb or (p_cores = v.cores and ram = v.ram_mb and p_disk_gb = v.disk_gb) then raise exception 'BAD_CONFIG'; end if;
  if p_cores > greatest(v.cores, s.max_cores) or p_ram_gb > greatest(ceil(v.ram_mb / 1024.0), s.max_ram_gb) or p_disk_gb > greatest(v.disk_gb, s.max_disk_gb, fr) then raise exception 'BAD_CONFIG'; end if;
  if (p_cores > v.cores and s.unit_cpu <= 0) or (ram > v.ram_mb and s.unit_ram <= 0) or (p_disk_gb > greatest(v.disk_gb, fr) and s.unit_disk <= 0) then raise exception 'NO_PRICE'; end if;
  select * into h from vm_hosts where id = v.host;
  if h.id is null or h.status not in ('ready', 'maint') or h.last_seen is null or h.last_seen < now() - interval '3 minutes' then raise exception 'HOST_OFF'; end if;
  u := _vm_used(h.id);
  if (u->>'ram_mb')::numeric + (ram - v.ram_mb) > _vm_num(h.info, 'ram_mb') - s.ram_reserve_mb
     or (u->>'cores')::numeric + (p_cores - v.cores) > _vm_num(h.info, 'threads') * s.cpu_over
     or (u->>'disk_gb')::numeric + (p_disk_gb - v.disk_gb) > _vm_num(h.info, 'disk_gb') * s.disk_over
     or p_cores > _vm_num(h.info, 'threads') then raise exception 'NO_CAPACITY'; end if;
  dm := (p_cores - v.cores) * s.unit_cpu + (ram - v.ram_mb) / 1024.0 * s.unit_ram
        + (greatest(0, p_disk_gb - fr) - greatest(0, v.disk_gb - fr)) * s.unit_disk;
  left_d := greatest(1, ceil(extract(epoch from v.expires_at - now()) / 86400.0)::int);
  price := case when dm <= 0 then 0 else greatest(1000, (round(dm * left_d / 30.0 / 1000.0) * 1000)::bigint) end;
  restart := p_cores <> v.cores or ram <> v.ram_mb;
  if coalesce(p_dry, false) then return jsonb_build_object('ok', true, 'dry', true,
     'price', case when price <= 0 then 0 else _sale_apply(_ctv_price(auth.uid(), price), 'prod:' || coalesce(s.custom_product::text, '')) end,
     'list_price', case when price <= 0 then 0 else _ctv_price(auth.uid(), price) end,
     'sale_pct', _xmas_pct('prod:' || coalesce(s.custom_product::text, '')),
     'days_left', left_d, 'restart', restart); end if;  -- v128
  if not _pc_rl('vmup:' || auth.uid()::text, 10, 3600) then raise exception 'SLOW_DOWN'; end if;
  if price > 0 then
    o := _vm_charge('Nâng cấp VPS-' || v.id || ' → ' || p_cores || ' vCPU · ' || p_ram_gb || ' GB RAM · ' || p_disk_gb || ' GB', left_d, price, p_promo);
  end if;
  np := case when not restart then v.plan
             else coalesce((select p.id from vm_plans p where p.enabled and p.product_id is not null and p.cores = p_cores and p.ram_mb = ram and p.disk_gb <= p_disk_gb order by p.disk_gb desc, p.sort limit 1), 'custom') end;
  update vm_vps set cores = p_cores, ram_mb = ram, disk_gb = p_disk_gb, plan = np, cfg_gen = cfg_gen + 1, cfg_at = now(), updated_at = now() where id = v.id;
  if o.id is not null and coalesce(o.total, 0) > 0 then
    begin insert into vm_rev_pay(order_id, vps_id, host, kind, amount, paid_at, start_at, end_at) values (o.id, v.id, v.host, 'upgrade', o.total, now(), now(), v.expires_at) on conflict (order_id) do nothing;
    exception when others then raise warning 'doanh thu VPS: bo qua (%)', sqlerrm;
    end;
  end if;
  if o.id is not null then
    begin perform _deliver(o.id, 'Đã nâng cấp VPS-' || v.id || ' lên ' || p_cores || ' vCPU · ' || p_ram_gb || ' GB RAM · ' || p_disk_gb || ' GB ổ.'
                                 || case when restart then ' VPS tự khởi động lại ~1–2 phút để nhận cấu hình mới (dữ liệu giữ nguyên).' else ' Ổ mới tự nới trong ~1 phút, không cần khởi động lại.' end);
    exception when others then raise warning 'giao đơn nâng cấp VPS lỗi: %', sqlerrm;
    end;
  end if;
  return jsonb_build_object('ok', true, 'price', coalesce(o.total, 0), 'order', o.id, 'restart', restart, 'days_left', left_d);
end $function$
;

-- ---------- 13. promo_check ----------
CREATE OR REPLACE FUNCTION public.promo_check(p_code text, p_scope text, p_phone uuid DEFAULT NULL::uuid, p_ram integer DEFAULT NULL::integer, p_cpu integer DEFAULT NULL::integer, p_days integer DEFAULT NULL::integer, p_qty integer DEFAULT 1, p_product uuid DEFAULT NULL::uuid, p_machine uuid DEFAULT NULL::uuid)
 RETURNS json
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
-- Xem trước (KHÔNG trừ tiền, KHÔNG tính lượt). Không báo lỗi — trả {ok:false, err} để ghi được lần nhập sai (chống dò mã).
-- v86: đơn mới có số lượng → giá gốc + giá CTV trừ % theo số lượng trước khi tính mã (khớp cloudphone_order_custom / buy_product)
declare me profiles; c promo_codes; v text := _promo_norm(p_code); pr cloudphone_pricing; m cloud_phones; p products; vm vps_machines;
        n int; base bigint; unit bigint; ctv bigint; disc bigint; q int := greatest(coalesce(p_qty, 1), 1); qd int := 0;
begin
  select * into me from profiles where id = auth.uid();
  if not found then return json_build_object('ok', false, 'err', 'NOT_LOGGED_IN'); end if;
  if v is null then return json_build_object('ok', false, 'err', 'PROMO_EMPTY'); end if;
  if _promo_fails_n(me.id) >= 10 then return json_build_object('ok', false, 'err', 'PROMO_TOO_MANY'); end if;
  select * into c from promo_codes where code = v;
  if not found or not c.active then
    insert into promo_fails(user_id) values (me.id);
    return json_build_object('ok', false, 'err', 'PROMO_INVALID');
  end if;
  if c.owner_id is not null and c.owner_id is distinct from me.id then              -- v34: mã vòng quay của tài khoản khác
    insert into promo_fails(user_id) values (me.id);
    return json_build_object('ok', false, 'err', 'PROMO_NOT_YOURS');
  end if;
  if c.starts_at is not null and now() < c.starts_at then return json_build_object('ok', false, 'err', 'PROMO_NOT_STARTED', 'starts_at', c.starts_at); end if;
  if c.expires_at is not null and now() >= c.expires_at then return json_build_object('ok', false, 'err', 'PROMO_EXPIRED'); end if;
  if c.max_uses is not null and c.used >= c.max_uses then return json_build_object('ok', false, 'err', 'PROMO_USED_UP'); end if;
  if c.kind = 'gift' then
    return json_build_object('ok', true, 'kind', 'gift', 'code', c.code, 'android', c.g_android, 'ram', c.g_ram, 'cpu', c.g_cpu,
                             'days', c.g_days, 'res', coalesce(c.g_res, '720x1280'), 'fps', coalesce(c.g_fps, 30));
  end if;
  if _promo_day_left(me.id) <= 0 then return json_build_object('ok', false, 'err', 'PROMO_DAY_LIMIT', 'limit', _promo_day_limit(), 'msg', _promo_day_msg()); end if;   -- v35
  if p_scope is null or not (p_scope = any(c.scopes)) then return json_build_object('ok', false, 'err', 'PROMO_SCOPE', 'scopes', c.scopes); end if;
  select count(*) into n from promo_redemptions where code_id = c.id and user_id = me.id and not reverted;
  if n >= c.per_user then return json_build_object('ok', false, 'err', 'PROMO_USER_LIMIT'); end if;
  select * into pr from cloudphone_pricing where id = 1;
  if p_scope = 'cp_new' then
    if p_ram is null or p_cpu is null or p_days is null then return json_build_object('ok', false, 'err', 'PROMO_CTX'); end if;
    unit := _cp_unit_base(pr, p_ram, p_cpu, p_days); base := unit * q; ctv := _ctv_price(me.id, unit) * q;
    qd := _qty_disc_pct('cp', q);                                                                    -- v86
    if qd > 0 then base := base * (100 - qd) / 100; ctv := ctv * (100 - qd) / 100; end if;          -- v86
  elsif p_scope in ('cp_renew', 'cp_upgrade') then
    select * into m from cloud_phones where id = p_phone and user_id = me.id;
    if not found then return json_build_object('ok', false, 'err', 'NO_PHONE'); end if;
    if p_scope = 'cp_renew' then
      if p_days is null or p_days < 1 then return json_build_object('ok', false, 'err', 'PROMO_CTX'); end if;
      base := _cp_unit_base(pr, m.ram, m.cpu, p_days);
    else
      if p_ram is null or p_cpu is null or m.expires_at is null then return json_build_object('ok', false, 'err', 'PROMO_CTX'); end if;
      base := _cp_upg_base(pr, m, p_ram, p_cpu);
    end if;
    ctv := _ctv_price(me.id, base);
    qd := _xmas_pct('cp'); if qd > 0 then base := base * (100 - qd) / 100; ctv := ctv * (100 - qd) / 100; end if;  -- v128
  elsif p_scope in ('vps_new', 'product') then
    select * into p from products where id = p_product;
    if not found then return json_build_object('ok', false, 'err', 'NO_PRODUCT'); end if;
    if (case when p.cat = 'vps' then 'vps_new' else 'product' end) <> p_scope then return json_build_object('ok', false, 'err', 'PROMO_SCOPE', 'scopes', c.scopes); end if;
    unit := _prod_unit(p, p_days);
    if unit is null then return json_build_object('ok', false, 'err', 'BAD_PLAN'); end if;
    base := unit * q; ctv := _ctv_price(me.id, unit) * q;
    qd := _qty_disc_pct('prod:' || p.id::text, q);                                                   -- v86
    if qd > 0 then base := base * (100 - qd) / 100; ctv := ctv * (100 - qd) / 100; end if;          -- v86
  elsif p_scope = 'vps_renew' then
    select * into vm from vps_machines where id = p_machine and user_id = me.id;
    if not found then return json_build_object('ok', false, 'err', 'NO_MACHINE'); end if;
    select * into p from products where id = vm.product_id;
    base := case when found then _vps_price(p, p_days) else vm.renew_price end;
    if base is null or p_days is null then return json_build_object('ok', false, 'err', 'BAD_PLAN'); end if;
    ctv := _ctv_price(me.id, base);
    qd := _xmas_pct('prod:' || coalesce(vm.product_id::text, '')); if qd > 0 then base := base * (100 - qd) / 100; ctv := ctv * (100 - qd) / 100; end if;  -- v128
  else
    return json_build_object('ok', false, 'err', 'PROMO_SCOPE', 'scopes', c.scopes);
  end if;
  if base < c.d_min_order then return json_build_object('ok', false, 'err', 'PROMO_MIN_ORDER', 'min_order', c.d_min_order, 'base', base); end if;
  disc := _promo_amount(c, base);
  return json_build_object('ok', true, 'kind', 'discount', 'code', c.code, 'percent', c.d_percent, 'amount', c.d_amount, 'max', c.d_max,
                           'base', base, 'ctv_price', ctv, 'discount', disc, 'price', least(ctv, base - disc),
                           'use_promo', base - disc < ctv, 'qty_pct', qd);                      -- KHÔNG trả ghi chú admin cho khách · v86: qty_pct
end $function$
;

-- ---------- 14. realphone_promo_check ----------
CREATE OR REPLACE FUNCTION public.realphone_promo_check(p_code text, p_model text DEFAULT NULL::text, p_days integer DEFAULT 1, p_qty integer DEFAULT 1, p_scope text DEFAULT 'cp_new'::text, p_phone uuid DEFAULT NULL::uuid)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare me uuid := auth.uid(); md real_models; base bigint; ctvp bigint; c promo_codes; v_disc bigint := 0; sc text; qd int := 0;
begin
  if me is null then return jsonb_build_object('ok', false, 'err', 'NOT_LOGGED_IN'); end if;
  if to_regprocedure('public._promo_get(text,uuid,text,bigint)') is null then return jsonb_build_object('ok', false, 'err', 'PROMO_OFF'); end if;
  if _promo_norm(p_code) is null then return jsonb_build_object('ok', false, 'err', 'PROMO_INVALID'); end if;
  if p_phone is not null then
    select m.* into md from real_models m join cloud_phones p on p.real_model = m.id where p.id = p_phone and p.user_id = me;
  else
    select * into md from real_models where id = p_model;
  end if;
  if md.id is null or md.price_day <= 0 or p_days is null or p_days < 1 then return jsonb_build_object('ok', false, 'err', 'PROMO_CTX'); end if;
  sc := case when p_scope = 'cp_renew' or p_phone is not null then 'cp_renew' else 'cp_new' end;
  base := public._real_unit_total(md.id, md.price_day, least(p_days, 365)) /* v101 */ * greatest(1, least(coalesce(p_qty, 1), 10));
  ctvp := _rp_ctv(me, base);
  if sc = 'cp_new' then                                                                              -- v86: chỉ thuê mới
    qd := _qty_disc_pct('real', greatest(1, least(coalesce(p_qty, 1), 10)));
    if qd > 0 then base := base * (100 - qd) / 100; ctvp := ctvp * (100 - qd) / 100; end if;
  else                                                                                               -- v128: gia hạn cũng được đợt giảm giá
    qd := _xmas_pct('real');
    if qd > 0 then base := base * (100 - qd) / 100; ctvp := ctvp * (100 - qd) / 100; end if;
  end if;
  begin
    c := _promo_get(p_code, me, sc, base);
    v_disc := coalesce(_promo_amount(c, base), 0);
  exception when others then
    return jsonb_build_object('ok', false, 'err', coalesce(substring(sqlerrm from '^(PROMO_[A-Z_]+)'), 'PROMO_INVALID'), 'base', base);
  end;
  if base - v_disc < ctvp then
    return jsonb_build_object('ok', true, 'kind', 'discount', 'use_promo', true, 'discount', v_disc, 'price', base - v_disc, 'base', base, 'code', c.code, 'qty_pct', qd);
  end if;
  return jsonb_build_object('ok', true, 'kind', 'discount', 'use_promo', false, 'discount', v_disc, 'price', ctvp, 'base', base, 'code', c.code, 'qty_pct', qd);
end $function$
;

-- ---------- 15. auto_renew_tick ----------
create or replace function public.auto_renew_tick() returns integer language plpgsql security definer set search_path to 'public' as $function$
-- v128 (02/01/2027 · #172): bản trước so real_device (uuid) với false nên mọi lượt đều lỗi, chưa máy nào được tự gia hạn.
-- Mỗi máy 1 khối riêng (1 máy lỗi không làm hỏng cả lượt) · lần trước còn chờ máy chủ cộng ngày thì không trừ tiền lần nữa · máy không còn → tắt tuỳ chọn.
declare
  r record; v_bal bigint; v_done int := 0; v_real boolean; v_exp timestamptz; v_stat text; v_err text; v_pend int; v_pc uuid; v_gone boolean; v_why text;
begin
  for r in
    select * from public.auto_renew_prefs
     where enabled = true and (last_try_at is null or last_try_at < now() - interval '25 minutes')
     order by updated_at asc limit 1000
  loop
    begin
      v_exp := null; v_stat := null; v_real := false; v_pend := 0; v_pc := null; v_gone := false; v_why := null;
      if r.kind = 'cp' then
        select expires_at, status, real_device is not null, coalesce(pending_renew_days, 0) into v_exp, v_stat, v_real, v_pend
          from public.cloud_phones where id = r.target_id::uuid and user_id = r.user_id;
        v_gone := not found or v_stat in ('cancelled', 'cancelling', 'deleted');
      elsif r.kind = 'pc' then
        select x.pc_id, x.state into v_pc, v_stat from public.pc_rentals x
         where x.user_id = r.user_id and (x.pc_id::text = r.target_id or x.id::text = r.target_id) and x.state in ('active', 'waiting')
         order by (x.state = 'active') desc, x.id desc limit 1;
        if not found then v_gone := true;
        elsif v_stat = 'active' and v_pc is not null then select rent_until into v_exp from public.pc_machines where id = v_pc;
        end if;
      elsif r.kind = 'vm' then
        select expires_at, status, end_why into v_exp, v_stat, v_why from public.vm_vps where id = r.target_id::bigint and user_id = r.user_id;
        v_gone := not found or v_stat = 'deleted' or coalesce(v_why, '') = 'cancelled';
      else
        v_gone := true;
      end if;

      if v_gone then
        update public.auto_renew_prefs set enabled = false, updated_at = now() where user_id = r.user_id and kind = r.kind and target_id = r.target_id;
        continue;
      end if;
      -- chỉ tự gia hạn khi còn ≤ 2 giờ trước hạn (hoặc đang trong thời gian giữ máy)
      if v_exp is null or v_exp > now() + interval '2 hours' or v_pend > 0 then continue; end if;

      select coalesce(balance, 0) into v_bal from public.profiles where id = r.user_id;
      if coalesce(v_bal, 0) <= 0 then
        update public.auto_renew_prefs set last_try_at = now(), last_err = 'Số dư ví không đủ — chưa tự gia hạn', updated_at = now()
         where user_id = r.user_id and kind = r.kind and target_id = r.target_id;
        continue;
      end if;

      perform set_config('cb.xmas_skip', '', true);
      perform set_config('request.jwt.claim.sub', r.user_id::text, true);
      perform set_config('request.jwt.claims', jsonb_build_object('sub', r.user_id::text, 'role', 'authenticated')::text, true);
      if r.kind = 'cp' then
        if v_real then perform public.realphone_renew(r.target_id::uuid, r.days, null, false);
        else perform public.cloudphone_renew(r.target_id::uuid, r.days, null, false); end if;
      elsif r.kind = 'pc' then perform public.pc_my_renew(v_pc, r.days);
      elsif r.kind = 'vm' then perform public.vm_my_renew(r.target_id::bigint, r.days, null);
      end if;
      update public.auto_renew_prefs set last_try_at = now(), last_ok_at = now(), last_err = null, updated_at = now()
       where user_id = r.user_id and kind = r.kind and target_id = r.target_id;
      v_done := v_done + 1;
    exception when others then
      v_err := left(coalesce(sqlerrm, 'ERR'), 180);
      update public.auto_renew_prefs
         set last_try_at = now(), last_err = case when v_err ilike '%INSUFFICIENT_BALANCE%' then 'Số dư ví không đủ để tự gia hạn' else v_err end, updated_at = now()
       where user_id = r.user_id and kind = r.kind and target_id = r.target_id;
    end;
  end loop;
  return v_done;
end $function$;

-- ---------- 16. Cờ phiên bản máy chủ cho web / app ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"xmas_sale_renew_v": 128, "auto_renew_v": 128}'::jsonb
 where id = 1;

commit;
notify pgrst, 'reload schema';
