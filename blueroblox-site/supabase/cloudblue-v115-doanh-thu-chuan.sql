-- =====================================================================================================
-- CloudBlue v115 (25/12/2026) — 💰 DOANH THU CHUẨN (#50): LOẠI TÀI KHOẢN THỬ + ĐỐI CHIẾU TIỀN THẬT
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   1. Tạo bảng public.rev_exclude lưu danh sách tài khoản không tính vào doanh thu / nạp tiền / số dư
--      (tài khoản thử nghiệm @example.com, tài khoản admin tự cộng tiền để thử máy...).
--   2. Tự động thêm mọi tài khoản có email '%@example.com' (cả hiện có lẫn mới tạo/đổi email qua
--      trigger trg_rev_exclude_auto — có bắt lỗi để KHÔNG BAO GIỜ làm hỏng đăng ký).
--   3. Cập nhật public._nadm_refresh() để mọi view trong schema nadm (orders, cp_sales, cp_rev_win,
--      pc_rev_pay, vm_rev_pay, topups, vps_machines, profiles) tự động loại cả admin lẫn rev_exclude.
--   4. Mở rộng public._stats() (giữ nguyên toàn bộ khoá cũ):
--      - Lọc ref_paid_total bỏ tài khoản bị loại;
--      - Thêm rev_v = 115, excluded_n, cash (today/month/prev/all theo từng kênh bank/crypto/play/manual),
--        bank_in (today/month khớp sao kê gốc, không lọc người), admin_credit (today/month/all),
--        days (14 ngày gần nhất theo giờ Việt Nam, mới nhất trước).
--   5. Thêm 2 RPC quản trị: admin_rev_exclude_list() và admin_rev_exclude_set(p_key, p_on, p_reason).
--
-- Chạy lại nhiều lần an toàn (idempotent).
--
-- Kiểm sau khi chạy:
--   select public._stats()->>'rev_v'; -- 115
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v115-kiem-thu.sql)
-- =====================================================================================================

begin;

-- ---------- 1. Bảng danh sách tài khoản loại khỏi doanh thu ----------
create table if not exists public.rev_exclude (
  user_id uuid primary key references public.profiles(id) on delete cascade,
  reason text check (char_length(reason) <= 200),
  auto boolean not null default false,
  by uuid,
  at timestamptz not null default now()
);
alter table public.rev_exclude enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.rev_exclude from public, anon, authenticated;
grant all on table public.rev_exclude to service_role;

-- ---------- 2. Hàm nội bộ kiểm tra tài khoản có bị loại khỏi doanh thu không ----------
create or replace function public._rev_excluded(p uuid)
returns boolean
language sql
stable
security definer
set search_path to 'public'
as $function$
  select exists (select 1 from public.profiles where id = p and role = 'admin')
      or exists (select 1 from public.rev_exclude where user_id = p);
$function$;
revoke all on function public._rev_excluded(uuid) from public;
revoke all on function public._rev_excluded(uuid) from anon, authenticated;

-- ---------- 3. Tự động loại tài khoản thử (@example.com) hiện có và mới tạo / đổi email ----------
insert into public.rev_exclude(user_id, reason, auto)
select id, 'Tài khoản thử (@example.com)', true
  from public.profiles
 where email ilike '%@example.com'
on conflict (user_id) do nothing;

create or replace function public._rev_exclude_auto_trg()
returns trigger
language plpgsql
security definer
set search_path to 'public'
as $function$
begin
  if new.email ilike '%@example.com' then
    begin
      insert into public.rev_exclude(user_id, reason, auto)
      values (new.id, 'Tài khoản thử (@example.com)', true)
      on conflict (user_id) do nothing;
    exception when others then
      null;
    end;
  end if;
  return new;
end $function$;
revoke all on function public._rev_exclude_auto_trg() from public;
revoke all on function public._rev_exclude_auto_trg() from anon, authenticated;

drop trigger if exists trg_rev_exclude_auto on public.profiles;
create trigger trg_rev_exclude_auto
  after insert or update of email on public.profiles
  for each row execute function public._rev_exclude_auto_trg();

-- ---------- 4. Cập nhật public._nadm_refresh() để loại cả admin lẫn rev_exclude ----------
create or replace function public._nadm_refresh()
returns text
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  made text := '';
  cols text;
  adm text := '(exists (select 1 from public.profiles pa where pa.id = %1$s and pa.role = ''admin'') or exists (select 1 from public.rev_exclude rx where rx.user_id = %1$s))';
begin
  -- v67 + v115: đơn mua của admin / tài khoản bị loại
  if to_regclass('public.orders') is not null then
    perform _nadm_view('orders', 'select o.* from public.orders o where not ' || format(adm, 'o.user_id'));
    made := made || 'orders ';
  end if;
  if to_regclass('public.cp_sales') is not null then
    perform _nadm_view('cp_sales', 'select s.* from public.cp_sales s where not ' || format(adm, 's.user_id'));
    made := made || 'cp_sales ';
  end if;
  if to_regclass('public.cp_rev_win') is not null and to_regclass('public.cp_sales') is not null then
    perform _nadm_view('cp_rev_win', 'select w.* from public.cp_rev_win w where not exists (select 1 from public.cp_sales s where s.id = w.sale_id and '
                                     || format(adm, 's.user_id') || ')');
    made := made || 'cp_rev_win ';
  end if;
  if to_regclass('public.pc_rev_pay') is not null then
    perform _nadm_view('pc_rev_pay', 'select p.* from public.pc_rev_pay p where not exists (select 1 from public.orders o where o.id = p.order_id and '
            || format(adm, 'o.user_id') || ')'
            || case when to_regclass('public.pc_rentals') is not null
                    then ' and not exists (select 1 from public.pc_rentals r where r.id = p.rental_id and ' || format(adm, 'r.user_id') || ')' else '' end);
    made := made || 'pc_rev_pay ';
  end if;
  if to_regclass('public.vm_rev_pay') is not null then
    perform _nadm_view('vm_rev_pay', 'select p.* from public.vm_rev_pay p where not exists (select 1 from public.orders o where o.id = p.order_id and '
            || format(adm, 'o.user_id') || ')'
            || case when to_regclass('public.vm_vps') is not null
                    then ' and not exists (select 1 from public.vm_vps v where v.id = p.vps_id and ' || format(adm, 'v.user_id') || ')' else '' end);
    made := made || 'vm_rev_pay ';
  end if;
  -- v68 + v115: lệnh nạp của admin / tài khoản bị loại
  if to_regclass('public.topups') is not null then
    perform _nadm_view('topups', 'select t.* from public.topups t where not ' || format(adm, 't.user_id'));
    made := made || 'topups ';
  end if;
  -- v68 + v115: số dư admin và tài khoản bị loại tính = 0 — GIỮ mọi dòng profiles
  if to_regclass('public.profiles') is not null
     and exists (select 1 from pg_attribute where attrelid = 'public.profiles'::regclass and attname = 'balance' and not attisdropped)
     and exists (select 1 from pg_attribute where attrelid = 'public.profiles'::regclass and attname = 'role' and not attisdropped) then
    select string_agg(case when a.attname = 'balance'
                           then format('(case when p.role = %L or exists (select 1 from public.rev_exclude rx where rx.user_id = p.id) then 0 else p.balance end)::%s as balance', 'admin', format_type(a.atttypid, a.atttypmod))
                           else 'p.' || quote_ident(a.attname) end, ', ' order by a.attnum)
      into cols
      from pg_attribute a where a.attrelid = 'public.profiles'::regclass and a.attnum > 0 and not a.attisdropped;
    perform _nadm_view('profiles', 'select ' || cols || ' from public.profiles p');
    made := made || 'profiles ';
  end if;
  -- v68 + v115: VPS của admin / tài khoản bị loại
  if to_regclass('public.vps_machines') is not null
     and exists (select 1 from pg_attribute where attrelid = 'public.vps_machines'::regclass and attname = 'user_id' and not attisdropped) then
    perform _nadm_view('vps_machines', 'select v.* from public.vps_machines v where not ' || format(adm, 'v.user_id'));
    made := made || 'vps_machines ';
  end if;
  return trim(made);
end $function$;
revoke all on function public._nadm_refresh() from public;
revoke all on function public._nadm_refresh() from anon, authenticated;

-- ---------- 5. Cập nhật public._stats() giữ nguyên mọi khoá cũ + thêm số liệu đối chiếu v115 ----------
create or replace function public._stats()
returns json
language sql
stable
security definer
set search_path to 'nadm', 'public'
as $function$
  with o as (
    select ord.total, ord.qty, ord.created_at, coalesce(p.cat, case when ord.days is not null then 'vps' else 'clone' end) as cat
    from orders ord left join public.products p on p.id = ord.product_id
    where ord.status = 'done'
  ),
  cp as (select amount, kind, created_at from cp_sales),
  tz as (
    select
      (now() at time zone 'Asia/Ho_Chi_Minh') as n,
      (now() at time zone 'Asia/Ho_Chi_Minh')::date as d_today,
      date_trunc('month', now() at time zone 'Asia/Ho_Chi_Minh')::date as m_cur,
      (date_trunc('month', now() at time zone 'Asia/Ho_Chi_Minh') - interval '1 month')::date as m_prev
  ),
  d as (
    select
      coalesce((select sum(total) from o), 0) as o_all,
      coalesce((select sum(total) from o where (created_at at time zone 'Asia/Ho_Chi_Minh')::date = (select d_today from tz)), 0) as o_day,
      coalesce((select sum(total) from o where date_trunc('month', created_at at time zone 'Asia/Ho_Chi_Minh')::date = (select m_cur from tz)), 0) as o_mon,
      coalesce((select sum(amount) from cp), 0) as c_all,
      coalesce((select sum(amount) from cp where (created_at at time zone 'Asia/Ho_Chi_Minh')::date = (select d_today from tz)), 0) as c_day,
      coalesce((select sum(amount) from cp where date_trunc('month', created_at at time zone 'Asia/Ho_Chi_Minh')::date = (select m_cur from tz)), 0) as c_mon
  ),
  tp as (
    select
      amount,
      via,
      (coalesce(done_at, created_at) at time zone 'Asia/Ho_Chi_Minh') as ts
    from topups
    where status = 'done'
  ),
  bi as (
    select
      amount,
      state,
      (at at time zone 'Asia/Ho_Chi_Minh') as ts
    from public.bank_in
  ),
  ac as (
    select
      delta,
      (at at time zone 'Asia/Ho_Chi_Minh') as ts
    from public.money_log
    where field = 'balance'
      and delta > 0
      and via in ('admin_adjust_balance', 'admin_set_balance', 'admin_users_bulk')
      and not public._rev_excluded(user_id)
  ),
  days_arr as (
    select coalesce(json_agg(
      json_build_object(
        'd', to_char(dt.d, 'YYYY-MM-DD'),
        'bank', coalesce((select sum(amount) from tp where ts::date = dt.d and via = 'sepay'), 0),
        'crypto', coalesce((select sum(amount) from tp where ts::date = dt.d and via = 'crypto'), 0),
        'play', coalesce((select sum(amount) from tp where ts::date = dt.d and via = 'play'), 0),
        'manual', coalesce((select sum(amount) from tp where ts::date = dt.d and (via is null or via not in ('sepay', 'crypto', 'play'))), 0),
        'admin_credit', coalesce((select sum(delta) from ac where ts::date = dt.d), 0),
        'bank_in', coalesce((select sum(amount) from bi where ts::date = dt.d), 0),
        'rev', coalesce((select sum(total) from o where (created_at at time zone 'Asia/Ho_Chi_Minh')::date = dt.d), 0)
             + coalesce((select sum(amount) from cp where (created_at at time zone 'Asia/Ho_Chi_Minh')::date = dt.d), 0)
      )
      order by dt.d desc
    ), '[]'::json) as arr
    from (
      select ((select d_today from tz) - gs)::date as d
      from generate_series(0, 13) gs
    ) dt
  )
  select json_build_object(
    'generated_at', to_char((select n from tz), 'HH24:MI DD/MM/YYYY'),
    'rev_v', 115,
    'excluded_n', (select count(*)::int from public.rev_exclude),
    'revenue_total',  (select o_all + c_all from d),
    'revenue_today',  (select o_day + c_day from d),
    'revenue_month',  (select o_mon + c_mon from d),
    'orders_done',    (select count(*) from o),
    'clone_qty',      coalesce((select sum(qty) from o where cat = 'clone'), 0),
    'clone_revenue',  coalesce((select sum(total) from o where cat = 'clone'), 0),
    'vps_orders',     (select count(*) from o where cat = 'vps'),
    'vps_revenue',    coalesce((select sum(total) from o where cat = 'vps'), 0),
    'topup_total',    coalesce((select sum(amount) from topups where status = 'done'), 0),
    'customers',      (select count(*) from profiles),
    'balance_total',  coalesce((select sum(balance) from profiles), 0),
    'vps_active',     (select count(*) from vps_machines where status = 'active'),
    'vps_expiring',   (select count(*) from vps_machines where status = 'active' and expires_at <= now() + interval '3 days' and expires_at > now()),
    'vps_expired',    (select count(*) from vps_machines where status = 'active' and expires_at <= now()),
    'cp_revenue_total', (select c_all from d),
    'cp_revenue_today', (select c_day from d),
    'cp_revenue_month', (select c_mon from d),
    'cp_new',         (select count(*) from cp where kind = 'new' and amount > 0),
    'cp_renews',      (select count(*) from cp where kind = 'renew'),
    'cp_upgrades',    (select count(*) from cp where kind = 'upgrade'),
    'cp_switches',    (select count(*) from cp where kind = 'switch'),
    'cp_free',        (select count(*) from cp where kind in ('free', 'gift')),
    'cp_active',      (select count(*) from public.cloud_phones where status = 'active'),
    'cp_expiring',    (select count(*) from public.cloud_phones where status = 'active' and expires_at > now() and expires_at <= now() + interval '1 day'),
    'ref_paid_total', coalesce((select sum(amount) from public.ref_commissions where not public._rev_excluded(referrer_id) and not public._rev_excluded(referee_id)), 0),
    'top_products',   coalesce((select json_agg(t order by t.revenue desc) from (
                        select product_name as name, count(*) as orders, sum(total) as revenue
                        from orders where status = 'done' group by product_name
                        union all
                        select '📱 ĐT đám mây (thuê + gia hạn + nâng cấp)', count(*) filter (where amount > 0), sum(amount)
                        from cp_sales having count(*) filter (where amount <> 0) > 0
                        order by 3 desc limit 6) t), '[]'::json),
    'cash', json_build_object(
      'today', (
        select json_build_object(
          'bank', coalesce(sum(amount) filter (where via = 'sepay'), 0),
          'crypto', coalesce(sum(amount) filter (where via = 'crypto'), 0),
          'play', coalesce(sum(amount) filter (where via = 'play'), 0),
          'manual', coalesce(sum(amount) filter (where via is null or via not in ('sepay', 'crypto', 'play')), 0),
          'total', coalesce(sum(amount), 0),
          'n', count(*)
        )
        from tp
        where ts::date = (select d_today from tz)
      ),
      'month', (
        select json_build_object(
          'bank', coalesce(sum(amount) filter (where via = 'sepay'), 0),
          'crypto', coalesce(sum(amount) filter (where via = 'crypto'), 0),
          'play', coalesce(sum(amount) filter (where via = 'play'), 0),
          'manual', coalesce(sum(amount) filter (where via is null or via not in ('sepay', 'crypto', 'play')), 0),
          'total', coalesce(sum(amount), 0),
          'n', count(*)
        )
        from tp
        where date_trunc('month', ts)::date = (select m_cur from tz)
      ),
      'prev', (
        select json_build_object(
          'bank', coalesce(sum(amount) filter (where via = 'sepay'), 0),
          'crypto', coalesce(sum(amount) filter (where via = 'crypto'), 0),
          'play', coalesce(sum(amount) filter (where via = 'play'), 0),
          'manual', coalesce(sum(amount) filter (where via is null or via not in ('sepay', 'crypto', 'play')), 0),
          'total', coalesce(sum(amount), 0),
          'n', count(*)
        )
        from tp
        where date_trunc('month', ts)::date = (select m_prev from tz)
      ),
      'all', (
        select json_build_object(
          'bank', coalesce(sum(amount) filter (where via = 'sepay'), 0),
          'crypto', coalesce(sum(amount) filter (where via = 'crypto'), 0),
          'play', coalesce(sum(amount) filter (where via = 'play'), 0),
          'manual', coalesce(sum(amount) filter (where via is null or via not in ('sepay', 'crypto', 'play')), 0),
          'total', coalesce(sum(amount), 0),
          'n', count(*)
        )
        from tp
      )
    ),
    'bank_in', json_build_object(
      'today', (
        select json_build_object(
          'sum', coalesce(sum(amount), 0),
          'unmatched', coalesce(sum(amount) filter (where coalesce(state, '') <> 'auto'), 0),
          'n_unmatched', count(*) filter (where coalesce(state, '') <> 'auto')
        )
        from bi
        where ts::date = (select d_today from tz)
      ),
      'month', (
        select json_build_object(
          'sum', coalesce(sum(amount), 0),
          'unmatched', coalesce(sum(amount) filter (where coalesce(state, '') <> 'auto'), 0),
          'n_unmatched', count(*) filter (where coalesce(state, '') <> 'auto')
        )
        from bi
        where date_trunc('month', ts)::date = (select m_cur from tz)
      )
    ),
    'admin_credit', json_build_object(
      'today', coalesce((select sum(delta) from ac where ts::date = (select d_today from tz)), 0),
      'month', coalesce((select sum(delta) from ac where date_trunc('month', ts)::date = (select m_cur from tz)), 0),
      'all', coalesce((select sum(delta) from ac), 0)
    ),
    'days', (select arr from days_arr)
  );
$function$;
revoke all on function public._stats() from public;
revoke all on function public._stats() from anon, authenticated;

-- ---------- 6. RPC quản trị danh sách tài khoản loại khỏi doanh thu + gợi ý ----------
create or replace function public.admin_rev_exclude_list()
returns json
language plpgsql
stable
security definer
set search_path to 'public'
as $function$
declare
  v_m_cur date := date_trunc('month', now() at time zone 'Asia/Ho_Chi_Minh')::date;
  v_rows json := '[]'::json;
  v_suggest json := '[]'::json;
  v_n int := 0;
begin
  if not public.is_admin() then
    raise exception 'NOT_ADMIN';
  end if;

  select count(*)::int into v_n from public.rev_exclude;

  select coalesce(json_agg(
    json_build_object(
      'user_id', x.user_id,
      'username', x.username,
      'email', x.email,
      'reason', x.reason,
      'auto', x.auto,
      'at', x.at,
      'topup', x.topup,
      'spent_month', x.spent_month,
      'balance', x.balance
    )
    order by x.at desc, x.user_id
  ), '[]'::json)
  into v_rows
  from (
    select
      rx.user_id,
      p.username,
      p.email,
      rx.reason,
      rx.auto,
      rx.at,
      coalesce((select sum(t.amount) from public.topups t where t.user_id = rx.user_id and t.status = 'done'), 0) as topup,
      coalesce((select sum(o.total) from public.orders o where o.user_id = rx.user_id and o.status = 'done' and date_trunc('month', o.created_at at time zone 'Asia/Ho_Chi_Minh')::date = v_m_cur), 0)
        + coalesce((select sum(s.amount) from public.cp_sales s where s.user_id = rx.user_id and date_trunc('month', s.created_at at time zone 'Asia/Ho_Chi_Minh')::date = v_m_cur), 0) as spent_month,
      coalesce(p.balance, 0) as balance
    from public.rev_exclude rx
    join public.profiles p on p.id = rx.user_id
  ) x;

  select coalesce(json_agg(
    json_build_object(
      'user_id', s.user_id,
      'username', s.username,
      'email', s.email,
      'credited', s.credited,
      'spent', s.spent,
      'balance', s.balance
    )
    order by s.credited desc, s.user_id
  ), '[]'::json)
  into v_suggest
  from (
    select
      p.id as user_id,
      p.username,
      p.email,
      m.credited,
      coalesce((select sum(o.total) from public.orders o where o.user_id = p.id and o.status = 'done'), 0)
        + coalesce((select sum(cs.amount) from public.cp_sales cs where cs.user_id = p.id), 0) as spent,
      coalesce(p.balance, 0) as balance
    from (
      select user_id, sum(delta) as credited
        from public.money_log
       where field = 'balance'
         and delta > 0
         and via in ('admin_adjust_balance', 'admin_set_balance', 'admin_users_bulk')
       group by user_id
      having sum(delta) > 0
    ) m
    join public.profiles p on p.id = m.user_id
    where coalesce(p.role, '') <> 'admin'
      and not exists (select 1 from public.rev_exclude rx where rx.user_id = p.id)
      and not exists (select 1 from public.topups t where t.user_id = p.id and t.status = 'done')
    order by m.credited desc, p.id
    limit 30
  ) s;

  return json_build_object(
    'rows', v_rows,
    'suggest', v_suggest,
    'n', v_n
  );
end $function$;
revoke all on function public.admin_rev_exclude_list() from public;
revoke all on function public.admin_rev_exclude_list() from anon;
grant execute on function public.admin_rev_exclude_list() to authenticated;

-- ---------- 7. RPC quản trị thêm / gỡ tài khoản khỏi rev_exclude ----------
create or replace function public.admin_rev_exclude_set(
  p_key text,
  p_on boolean,
  p_reason text default null
)
returns json
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  v_key text := btrim(coalesce(p_key, ''));
  v_u public.profiles;
  v_rsn text := left(nullif(btrim(coalesce(p_reason, '')), ''), 200);
begin
  if not public.is_admin() then
    raise exception 'NOT_ADMIN';
  end if;

  if v_key = '' or p_on is null then
    raise exception 'RX_BAD';
  end if;

  if v_key ~ '^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$' then
    select * into v_u
      from public.profiles
     where id = v_key::uuid
     limit 1;
  end if;

  if v_u.id is null then
    select * into v_u
      from public.profiles
     where lower(email) = lower(v_key)
        or lower(username) = lower(v_key)
     limit 1;
  end if;

  if v_u.id is null then
    raise exception 'RX_NOT_FOUND';
  end if;

  if v_u.role = 'admin' then
    raise exception 'RX_ADMIN';
  end if;

  if p_on is true then
    insert into public.rev_exclude(user_id, reason, auto, by, at)
    values (v_u.id, v_rsn, false, auth.uid(), now())
    on conflict (user_id) do update
       set reason = excluded.reason,
           auto = false,
           by = excluded.by,
           at = excluded.at;
  else
    delete from public.rev_exclude where user_id = v_u.id;
  end if;

  return json_build_object(
    'ok', true,
    'user_id', v_u.id,
    'username', v_u.username,
    'on', p_on
  );
end $function$;
revoke all on function public.admin_rev_exclude_set(text, boolean, text) from public;
revoke all on function public.admin_rev_exclude_set(text, boolean, text) from anon;
grant execute on function public.admin_rev_exclude_set(text, boolean, text) to authenticated;

-- ---------- 8. Dựng lại toàn bộ view trong schema nadm theo luật mới ----------
select public._nadm_refresh();

commit;
notify pgrst, 'reload schema';
