-- =====================================================================================================
-- CloudBlue v126 (29/12/2026) — 🌐 PROXY: hết hạn quá 5 giờ tự biến mất + doanh thu proxy tính riêng (#123)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   1. px_settings.grace_h 24 → 5: proxy hết hạn quá 5 giờ thì KHÔNG còn ở ô « Proxy của bạn », không gia hạn được
--      nữa và ô (IP) được nhả ra bán lại. Đổi số giờ sau này: Quản trị › 🌐 Proxy › « Giữ IP sau hết hạn (giờ) ».
--      (chỉ đổi khi đang là 24 — chạy lại tệp này không đè số admin đã tự chỉnh)
--   2. _rev_events_sql(): đơn proxy thành dịch vụ riêng 'px'. Trước đây tiền bán proxy nằm lẫn trong « 🛒 Cửa hàng »
--      ở bảng « 📊 Doanh thu theo dịch vụ » (admin_rev_services / admin_rev_list).
--   3. px_admin_revenue(p_months): số liệu cho khung « 💰 Doanh thu proxy » — hôm nay / tháng này / tháng trước / tổng,
--      thuê mới / gia hạn, theo tháng, theo loại (IPv6 · IPv4 × riêng · share), 20 lượt trả tiền gần nhất.
--      Tính trên nadm.orders → KHÔNG tính tài khoản admin + tài khoản thử (rev_exclude); proxy tặng 0đ đếm riêng.
--   4. px_admin_state(): « Doanh thu tháng này » theo tháng giờ Việt Nam + chỉ đơn đã xong (khớp px_admin_revenue).
--   5. px_admin_proxy('extend'): proxy đã quá giờ giữ mà ô của nó đang có khách khác → UNIT_TAKEN,
--      không để 2 khách chung 1 ô (ô nhả sớm hơn trước nên dễ gặp hơn).
--
-- Không đụng số dư, không tạo / sửa đơn hàng, không xoá proxy nào (dòng cũ vẫn nằm trong bảng của admin).
-- Chạy lại nhiều lần an toàn (idempotent).
--
-- Kiểm sau khi chạy: select grace_h from px_settings;  -- 5
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v126-kiem-thu.sql — tự hoàn tác)
-- =====================================================================================================

begin;

-- ---------- 1. Giữ IP 5 giờ sau hết hạn ----------
update public.px_settings set grace_h = 5, updated_at = now() where id = 1 and grace_h = 24;

-- ---------- 2. Doanh thu theo dịch vụ: tách 'px' khỏi 'shop' ----------
create or replace function public._rev_events_sql()
 returns text
 language plpgsql
 stable security definer
 set search_path to 'nadm', 'public'
as $function$
declare q text := ''; pcp text := 'null::uuid'; vmp text := 'false'; pxp text := 'false';
        has_pc boolean := to_regclass('pc_rev_pay') is not null; has_vm boolean := to_regclass('vm_rev_pay') is not null;
begin
  if to_regclass('cp_sales') is not null then
    q := q || $q$
      select case when coalesce(cp.real, false) then 'real' else 'cp' end as svc,
             case when s.kind in ('new', 'renew', 'upgrade', 'switch', 'refund') then s.kind when s.kind = 'disk' then 'upgrade' else 'other' end as kind,
             coalesce(s.amount, 0)::numeric as amt, s.created_at as at, s.user_id, coalesce(cp.name, 'Máy ' || left(coalesce(s.phone_id::text, '?'), 8)) as item,
             s.days::int as days, s.phone_id::text as ref
        from cp_sales s
        left join lateral (select p.name, (to_jsonb(p) ->> 'real_device') is not null as real from public.cloud_phones p where p.id = s.phone_id) cp on true
       where coalesce(s.amount, 0) <> 0 $q$;
  end if;
  if to_regclass('orders') is not null then
    if to_regclass('public.pc_settings') is not null then pcp := '(select ps.sell_product from public.pc_settings ps where ps.id = 1)'; end if;
    if to_regclass('public.vm_plans') is not null then vmp := 'o.product_id in (select vp.product_id from public.vm_plans vp where vp.product_id is not null)'; end if;
    -- v126: đơn proxy = sản phẩm riêng của px_settings, hoặc tên đơn do _px_charge đặt (phòng khi sản phẩm bị tạo lại)
    if to_regclass('public.px_settings') is not null then
      pxp := $x$(o.product_id in (select xs.product from public.px_settings xs where xs.product is not null) or coalesce(o.product_name, '') ~ '^(Gia hạn )?Proxy dân cư')$x$;
    end if;
    if has_pc then
      q := q || case when q = '' then '' else ' union all ' end || $q$
        select 'pc', case when p.kind = 'renew' then 'renew' else 'new' end, coalesce(p.amount, o.total, 0)::numeric, coalesce(o.created_at, p.paid_at),
               o.user_id, coalesce((select pm.name from public.pc_machines pm where pm.id = coalesce(p.pc_id,
                        (select r.pc_id from public.pc_rentals r where r.id = p.rental_id))), o.product_name, 'VPS GPU'),
               o.days::int, p.rental_id::text
          from pc_rev_pay p join orders o on o.id = p.order_id
         where o.status = 'done' and coalesce(p.amount, o.total, 0) <> 0 $q$;
    end if;
    if has_vm then
      q := q || case when q = '' then '' else ' union all ' end || $q$
        select 'vm', case when p.kind in ('renew', 'upgrade') then p.kind else 'new' end, coalesce(p.amount, o.total, 0)::numeric, coalesce(o.created_at, p.paid_at),
               o.user_id, coalesce((select coalesce(nullif(to_jsonb(v) ->> 'label', ''), to_jsonb(v) ->> 'name') from public.vm_vps v where v.id = p.vps_id),
                                   o.product_name, 'VPS NVMe'),
               o.days::int, p.vps_id::text
          from vm_rev_pay p join orders o on o.id = p.order_id
         where o.status = 'done' and coalesce(p.amount, o.total, 0) <> 0 $q$;
    end if;
    q := q || case when q = '' then '' else ' union all ' end || format($q$
      select case when o.product_id is not distinct from %1$s and o.product_id is not null then 'pc'
                  when %2$s then 'vm'
                  when %5$s then 'px'
                  when pr.cat = 'vps' then 'vps' else 'shop' end,
             case when left(coalesce(o.items, ''), 80) ~* '^\s*gia hạn' or coalesce(o.product_name, '') ~* '^\s*gia hạn' then 'renew' else 'new' end,
             coalesce(o.total, 0)::numeric, o.created_at, o.user_id, coalesce(o.product_name, pr.name, 'Đơn hàng'), o.days::int, o.id::text
        from orders o left join public.products pr on pr.id = o.product_id
       where o.status = 'done' and coalesce(o.total, 0) <> 0 %3$s %4$s $q$, pcp, vmp,
      case when has_pc then 'and not exists (select 1 from pc_rev_pay x where x.order_id = o.id)' else '' end,
      case when has_vm then 'and not exists (select 1 from vm_rev_pay x where x.order_id = o.id)' else '' end, pxp);
  end if;
  return nullif(q, '');
end $function$;
revoke all on function public._rev_events_sql() from public;
revoke all on function public._rev_events_sql() from anon, authenticated;

-- ---------- 3. Khung « 💰 Doanh thu proxy » ----------
create or replace function public.px_admin_revenue(p_months integer default 6)
 returns jsonb
 language plpgsql
 stable security definer
 set search_path to 'nadm', 'public'
as $function$
declare z constant text := 'Asia/Ho_Chi_Minh'; res jsonb;
        d0 date := (now() at time zone z)::date;
        m0 date := date_trunc('month', now() at time zone z)::date;
        m1 date := (date_trunc('month', now() at time zone z) - interval '1 month')::date;
        k int := greatest(1, least(coalesce(p_months, 6), 24));
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  with a as materialized (                       -- mọi đơn proxy đã xong, kể cả admin / tài khoản thử (chỉ để đếm phần KHÔNG tính)
    select x.id, x.total::bigint as amt, x.created_at, x.user_id, x.days, coalesce(x.product_name, 'Proxy dân cư') as nm
      from public.orders x
     where x.status = 'done' and coalesce(x.total, 0) <> 0
       and (x.product_id = (select s.product from public.px_settings s where s.id = 1) or coalesce(x.product_name, '') ~ '^(Gia hạn )?Proxy dân cư')
  ), o as materialized (                         -- tiền khách thật: nadm.orders đã bỏ admin + rev_exclude
    select a.id, a.amt, a.created_at, a.user_id, a.days, a.nm,
           (a.created_at at time zone z)::date as d, date_trunc('month', a.created_at at time zone z)::date as m,
           case when a.nm ~* '^\s*gia hạn' then 'renew' else 'new' end as kind,
           case when a.nm ~* 'ipv4' then 'v4' else 'v6' end as ip,
           coalesce(substring(a.nm from 'share ([1-5]) người')::int, 1) as share,
           coalesce(substring(a.nm from ' × ([0-9]{1,3})')::int, 1) as px
      from a where exists (select 1 from orders n where n.id = a.id)
  )
  select jsonb_build_object('ok', true, 'v', 126, 'at', now(),
    'today', coalesce(sum(amt) filter (where d = d0), 0), 'today_n', count(*) filter (where d = d0),
    'month', coalesce(sum(amt) filter (where m = m0), 0), 'month_n', count(*) filter (where m = m0),
    'prev', coalesce(sum(amt) filter (where m = m1), 0), 'prev_n', count(*) filter (where m = m1),
    'total', coalesce(sum(amt), 0), 'total_n', count(*),
    'new_amt', coalesce(sum(amt) filter (where kind = 'new'), 0), 'new_n', count(*) filter (where kind = 'new'),
    'renew_amt', coalesce(sum(amt) filter (where kind = 'renew'), 0), 'renew_n', count(*) filter (where kind = 'renew'),
    'px_sold', coalesce(sum(px) filter (where kind = 'new'), 0),
    'gift_n', (select count(*) from public.px_proxies g where g.order_id is null and coalesce(g.price, 0) = 0),
    'skip_n', (select count(*) from a) - count(*),
    'skip_amt', (select coalesce(sum(a.amt), 0) from a) - coalesce(sum(amt), 0),
    'by_type', (select coalesce(jsonb_agg(jsonb_build_object('kind', t.ip, 'share', t.share, 'n', t.n, 'px', t.px, 'month', t.mo, 'total', t.tot)
                                          order by t.tot desc, t.ip desc, t.share), '[]'::jsonb)
                  from (select y.ip, y.share, count(*) as n, coalesce(sum(y.px) filter (where y.kind = 'new'), 0) as px,
                               coalesce(sum(y.amt) filter (where y.m = m0), 0) as mo, sum(y.amt) as tot
                          from o y group by y.ip, y.share) t),
    'months', (select coalesce(jsonb_agg(jsonb_build_object('month', to_char(t.mm, 'YYYY-MM'), 'closed', t.mm < m0, 'amt', t.amt, 'n', t.n,
                                                            'new_amt', t.na, 'renew_amt', t.ra) order by t.mm desc), '[]'::jsonb)
                 from (select g.mm, coalesce(sum(y.amt), 0) as amt, count(y.id) as n,
                              coalesce(sum(y.amt) filter (where y.kind = 'new'), 0) as na, coalesce(sum(y.amt) filter (where y.kind = 'renew'), 0) as ra
                         from (select (m0 - make_interval(months => i))::date as mm from generate_series(0, k - 1) i) g
                         left join o y on y.m = g.mm group by g.mm) t
                where t.n > 0 or t.mm = m0),
    'recent', (select coalesce(jsonb_agg(jsonb_build_object('at', t.created_at, 'user', coalesce(pf.username, '?'), 'kind', t.kind, 'item', t.nm,
                                                            'days', t.days, 'amt', t.amt) order by t.created_at desc, t.id), '[]'::jsonb)
                 from (select y.* from o y order by y.created_at desc, y.id limit 20) t left join public.profiles pf on pf.id = t.user_id))
    into res from o;
  return res;
end $function$;
revoke all on function public.px_admin_revenue(integer) from public;
revoke all on function public.px_admin_revenue(integer) from anon;
grant execute on function public.px_admin_revenue(integer) to authenticated;

-- ---------- 4. px_admin_state: « Doanh thu tháng này » theo giờ Việt Nam, chỉ đơn đã xong ----------
create or replace function public.px_admin_state()
 returns jsonb
 language plpgsql
 stable security definer
 set search_path to 'nadm', 'public'
as $function$
declare s px_settings; hs jsonb; ps jsonb; st jsonb := '{}'::jsonb; k text;
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  select * into s from px_settings where id = 1;
  select coalesce(jsonb_agg(jsonb_build_object('id', h.id, 'name', h.name, 'status', h.status, 'online', h.last_seen > now() - interval '3 minutes',
           'px', coalesce((h.metrics->'px'->>'ok') = 'true', false), 'v6', coalesce(h.metrics->'px'->>'v6', ''),
           'sess', case when jsonb_typeof(h.metrics->'px'->'ppp'->'k') = 'array' then h.metrics->'px'->'ppp'->'k' else '[]'::jsonb end,
           'pk', coalesce(x.pk, h.metrics->'px'->>'pk'), 'ppp_gen', coalesce(x.ppp_gen, 0), 'ppp_ok', coalesce(x.ppp_ok, 0), 'ppp_wait', x.ppp_enc is not null,
           'ppp_err', x.ppp_err, 'ppp_at', x.ppp_at, 'synced_at', x.synced_at, 'ver', x.ver, 'ep', _px_ep(s, h),
           'lan', coalesce(h.metrics->'px'->>'host', h.info->>'lan_ip', ''), 'acct', coalesce((h.metrics->'px'->'ppp'->>'acct') = 'true', false),
           'disc', h.metrics->'px'->'ppp'->'disc',
           'used6', (select count(distinct b.unit) from _px_busy(s) b where b.host = h.id and b.kind = 'v6'),
           'used4', (select count(distinct b.unit) from _px_busy(s) b where b.host = h.id and b.kind = 'v4'),
           'n', (select count(*) from _px_busy(s) b where b.host = h.id)) order by h.created_at), '[]'::jsonb)
    into hs from vm_hosts h left join px_hosts x on x.host = h.id where h.status <> 'new';
  select coalesce(jsonb_agg(r order by (r->>'id')::bigint desc), '[]'::jsonb) into ps from (
    select jsonb_build_object('id', p.id, 'user', coalesce(pr.username, '?'), 'email', coalesce(pr.email, ''), 'host', coalesce(h.name, '?'), 'kind', p.kind,
             'unit', p.unit, 'share', p.share, 'username', p.username, 'ip', coalesce(p.exit_ip, ''), 'until', p.expires_at, 'status', p.status,
             'expired', p.expires_at <= now(), 'price', p.price, 'created_at', p.created_at, 'label', coalesce(p.label, '')) r
      from px_proxies p left join profiles pr on pr.id = p.user_id left join vm_hosts h on h.id = p.host
     where p.status = 'active' or p.revoked_at > now() - interval '7 days'
     order by p.id desc limit 1500) q;
  foreach k in array array['v6', 'v4'] loop
    st := st || jsonb_build_object(k, (select jsonb_object_agg(x::text, _px_stock(s, k, x)) from generate_series(1, 5) x));
  end loop;
  return jsonb_build_object('settings', to_jsonb(s) - 'product', 'hosts', hs, 'proxies', ps, 'stock', st, 'v', 63,
    'active', (select count(*) from px_proxies where status = 'active' and expires_at > now()),
    'revenue_month', (select coalesce(sum(o.total), 0) from orders o
                       where (o.product_id = s.product or coalesce(o.product_name, '') ~ '^(Gia hạn )?Proxy dân cư') and o.status = 'done'
                         and o.created_at >= date_trunc('month', now() at time zone 'Asia/Ho_Chi_Minh') at time zone 'Asia/Ho_Chi_Minh'));
end $function$;
revoke all on function public.px_admin_state() from public;
revoke all on function public.px_admin_state() from anon;
grant execute on function public.px_admin_state() to authenticated;

-- ---------- 5. px_admin_proxy: cộng ngày cho proxy đã quá giờ giữ → ô phải còn trống ----------
create or replace function public.px_admin_proxy(p_id bigint, p_act text, p_arg jsonb default '{}'::jsonb)
 returns jsonb
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare p px_proxies; d int; s px_settings;
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  select * into p from px_proxies where id = p_id for update;
  if p.id is null then raise exception 'NOT_FOUND'; end if;
  if p_act = 'revoke' then
    update px_proxies set status = 'revoked', revoked_at = now() where id = p.id;
  elsif p_act = 'restore' then
    if exists (select 1 from px_proxies b where b.host = p.host and b.kind = p.kind and b.unit = p.unit and b.id <> p.id and b.status = 'active'
                and b.expires_at > now() and (b.share <> p.share or (select count(*) from px_proxies c where c.host = p.host and c.kind = p.kind and c.unit = p.unit and c.status = 'active' and c.expires_at > now()) >= p.share)) then
      raise exception 'UNIT_TAKEN';
    end if;
    update px_proxies set status = 'active', revoked_at = null where id = p.id;
  elsif p_act = 'extend' then
    d := case when jsonb_typeof(p_arg->'days') = 'number' then (p_arg->>'days')::numeric::int end;
    if d is null or d not between 1 and 3650 then raise exception 'BAD_DAYS'; end if;
    select * into s from px_settings where id = 1;
    if p.expires_at <= now() - make_interval(hours => s.grace_h) then      -- v126: ô đã nhả ra bán → khoá chung với _px_make rồi xem còn trống không
      perform pg_advisory_xact_lock(62062062);
      if exists (select 1 from _px_busy(s) b where b.host = p.host and b.kind = p.kind and b.unit = p.unit and b.id <> p.id
                  and (b.share <> p.share or (select count(*) from _px_busy(s) c where c.host = p.host and c.kind = p.kind and c.unit = p.unit and c.id <> p.id) >= p.share)) then
        raise exception 'UNIT_TAKEN';
      end if;
    end if;
    update px_proxies set expires_at = greatest(expires_at, now()) + make_interval(days => d) where id = p.id;
  elsif p_act = 'new_pass' then
    update px_proxies set password = substr(replace(gen_random_uuid()::text, '-', ''), 1, 16) where id = p.id;
  elsif p_act = 'delete' then
    delete from px_proxies where id = p.id;
    return jsonb_build_object('ok', true, 'deleted', true);
  else
    raise exception 'BAD_ACT';
  end if;
  return jsonb_build_object('ok', true) || (select to_jsonb(x) - 'password' - 'rot' from px_proxies x where x.id = p.id);
end $function$;
revoke all on function public.px_admin_proxy(bigint, text, jsonb) from public;
revoke all on function public.px_admin_proxy(bigint, text, jsonb) from anon;
grant execute on function public.px_admin_proxy(bigint, text, jsonb) to authenticated;

commit;
notify pgrst, 'reload schema';
