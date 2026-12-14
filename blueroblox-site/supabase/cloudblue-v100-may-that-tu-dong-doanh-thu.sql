-- =====================================================================================================
-- CloudBlue v100 (14/12/2026) — #169 · Admin Máy thật:
--   1. admin_real_add_days(p_phone_ids, p_days, p_note): cộng thêm ngày tay cho máy thật đang thuê
--      (gồm cả máy thật thuê thử; ghi lịch sử cp_sales 'bonus' 0đ, cập nhật trial_end nếu có).
--   2. admin_real_revenue(p_months): tự động tính doanh thu bán thật của Máy thật (không tính tài khoản
--      admin & không tính đơn thử 0đ), gom theo hôm nay / tháng này / tháng trước / tổng / mẫu máy / từng máy.
--
-- Chạy lại nhiều lần được (idempotent). Cuối file đặt settings.data.real_rev_v = 100 và reload PostgREST.
--
-- Kiểm sau khi chạy:
--   select data->'real_rev_v' v from public.settings where id = 1; -- v = 100
--   select proname from pg_proc where proname in ('admin_real_add_days', 'admin_real_revenue');
-- =====================================================================================================

-- ---------- 1. Cho phép admin cộng ngày cả trên đơn máy thật thuê thử (qua cờ nội bộ cb.adm_days) ----------
create or replace function public._real_test_no_renew()
returns trigger
language plpgsql
security definer
set search_path = public
as $function$
begin
  if current_setting('cb.adm_days', true) = '1' then
    return new;
  end if;
  if old.real_device is not null and (coalesce(old.real_test, false) or coalesce(old.trial_hours, 0) > 0) then
    if coalesce(new.pending_renew_days, 0) > coalesce(old.pending_renew_days, 0)
       or coalesce(new.days, 0) > coalesce(old.days, 0) then
      raise exception 'REAL_TEST_NO_RENEW: Máy thật thuê thử không gia hạn được — hết giờ máy tự trả, hãy thuê máy thường.';
    end if;
  end if;
  return new;
end $function$;
revoke all on function public._real_test_no_renew() from public;
revoke all on function public._real_test_no_renew() from anon, authenticated;

-- ---------- 2. Admin cộng thêm ngày cho 1 hoặc nhiều máy thật ----------
create or replace function public.admin_real_add_days(
  p_phone_ids uuid[],
  p_days integer,
  p_note text default null::text
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
declare
  v_id uuid;
  r public.cloud_phones;
  v_added int := 0;
  v_skipped jsonb := '[]'::jsonb;
  v_base timestamptz;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;
  if p_days is null or p_days < 1 or p_days > 365 then
    raise exception 'BAD_DAYS: Số ngày phải từ 1 đến 365.';
  end if;
  if p_phone_ids is null or coalesce(array_length(p_phone_ids, 1), 0) = 0 then
    return jsonb_build_object('added', 0, 'skipped', '[]'::jsonb);
  end if;

  perform set_config('cb.adm_days', '1', true);

  foreach v_id in array p_phone_ids loop
    select * into r from public.cloud_phones where id = v_id for update;
    if not found then
      v_skipped := v_skipped || jsonb_build_array(jsonb_build_object('id', v_id, 'name', '?', 'why', 'không tìm thấy đơn'));
      continue;
    end if;
    if r.real_device is null then
      v_skipped := v_skipped || jsonb_build_array(jsonb_build_object('id', v_id, 'name', coalesce(r.name, '?'), 'why', 'không phải máy thật'));
      continue;
    end if;
    if r.status not in ('active', 'expired') then
      v_skipped := v_skipped || jsonb_build_array(jsonb_build_object('id', v_id, 'name', coalesce(r.name, '?'), 'why', 'trạng thái ' || coalesce(r.status, '?')));
      continue;
    end if;

    v_base := greatest(coalesce(r.trial_end, r.expires_at, now()), coalesce(r.expires_at, now()), now());
    update public.cloud_phones
       set pending_renew_days = coalesce(pending_renew_days, 0) + p_days,
           status = 'active',
           error = null,
           trial_end = case when trial_end is not null then v_base + make_interval(days => p_days) else null end,
           updated_at = now()
     where id = r.id;

    insert into public.cp_sales(user_id, phone_id, kind, android, ram, cpu, days, amount, blue, base, promo)
    values (r.user_id, r.id, 'bonus', r.android, r.ram, r.cpu, p_days, 0, 0, 0, null);

    v_added := v_added + 1;
  end loop;

  perform set_config('cb.adm_days', '', true);
  return jsonb_build_object('added', v_added, 'skipped', v_skipped);
end $function$;

revoke all on function public.admin_real_add_days(uuid[], integer, text) from public;
revoke all on function public.admin_real_add_days(uuid[], integer, text) from anon;
grant execute on function public.admin_real_add_days(uuid[], integer, text) to authenticated;

-- ---------- 3. Tính doanh thu bán thật của Máy thật (tự động, bỏ tài khoản admin & đơn 0đ) ----------
create or replace function public.admin_real_revenue(p_months integer default 6)
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  v_tz text := 'Asia/Ho_Chi_Minh';
  v_today_start timestamptz := (date_trunc('day', now() at time zone v_tz)) at time zone v_tz;
  v_mon_start   timestamptz := (date_trunc('month', now() at time zone v_tz)) at time zone v_tz;
  v_prev_start  timestamptz := (date_trunc('month', (now() at time zone v_tz) - interval '1 month')) at time zone v_tz;
  v_today bigint := 0;
  v_today_n int := 0;
  v_month bigint := 0;
  v_month_n int := 0;
  v_prev bigint := 0;
  v_total bigint := 0;
  v_paid_n int := 0;
  v_new_amt bigint := 0;
  v_new_n int := 0;
  v_ren_amt bigint := 0;
  v_ren_n int := 0;
  v_tp_n int := 0;
  v_tf_n int := 0;
  v_ref_amt bigint := 0;
  v_ref_n int := 0;
  v_by_model jsonb := '[]'::jsonb;
  v_by_device jsonb := '[]'::jsonb;
  v_recent jsonb := '[]'::jsonb;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  select
    coalesce(sum(case when s.amount > 0 and s.created_at >= v_today_start then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.amount > 0 and s.created_at >= v_today_start)::int,
    coalesce(sum(case when s.amount > 0 and s.created_at >= v_mon_start then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.amount > 0 and s.created_at >= v_mon_start)::int,
    coalesce(sum(case when s.amount > 0 and s.created_at >= v_prev_start and s.created_at < v_mon_start then s.amount else 0 end), 0)::bigint,
    coalesce(sum(case when s.amount > 0 then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.amount > 0)::int,
    coalesce(sum(case when s.kind = 'new' and not coalesce(cp.real_test, false) and s.amount > 0 then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.kind = 'new' and not coalesce(cp.real_test, false) and s.amount > 0)::int,
    coalesce(sum(case when s.kind = 'renew' and s.amount > 0 then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.kind = 'renew' and s.amount > 0)::int,
    count(*) filter (where coalesce(cp.real_test, false) and s.amount > 0)::int,
    count(*) filter (where coalesce(cp.real_test, false) and s.amount <= 0)::int,
    coalesce(sum(case when s.kind = 'refund' or s.amount < 0 then s.amount else 0 end), 0)::bigint,
    count(*) filter (where s.kind = 'refund' or s.amount < 0)::int
  into
    v_today, v_today_n, v_month, v_month_n, v_prev, v_total, v_paid_n,
    v_new_amt, v_new_n, v_ren_amt, v_ren_n, v_tp_n, v_tf_n, v_ref_amt, v_ref_n
  from public.cp_sales s
  join public.cloud_phones cp on cp.id = s.phone_id
  join public.profiles u on u.id = s.user_id
  where cp.real_device is not null
    and coalesce(u.role, '') <> 'admin';

  select coalesce(jsonb_agg(row_to_json(z) order by z.total desc), '[]'::jsonb)
    into v_by_model
    from (
      select
        coalesce(cp.real_model, '?') as model_id,
        coalesce(m.name, cp.real_model, '?') as name,
        count(*) filter (where s.amount > 0)::int as orders,
        coalesce(sum(case when s.amount > 0 and s.created_at >= v_mon_start then s.amount else 0 end), 0)::bigint as month,
        coalesce(sum(case when s.amount > 0 then s.amount else 0 end), 0)::bigint as total
      from public.cp_sales s
      join public.cloud_phones cp on cp.id = s.phone_id
      join public.profiles u on u.id = s.user_id
      left join public.real_models m on m.id = cp.real_model
      where cp.real_device is not null
        and coalesce(u.role, '') <> 'admin'
        and s.amount > 0
      group by cp.real_model, m.name
    ) z;

  select coalesce(jsonb_agg(row_to_json(z) order by z.total desc), '[]'::jsonb)
    into v_by_device
    from (
      select
        cp.real_device as device_id,
        coalesce(d.label, cp.name, cp.real_device::text) as label,
        count(*) filter (where s.amount > 0)::int as orders,
        coalesce(sum(case when s.amount > 0 and s.created_at >= v_mon_start then s.amount else 0 end), 0)::bigint as month,
        coalesce(sum(case when s.amount > 0 then s.amount else 0 end), 0)::bigint as total
      from public.cp_sales s
      join public.cloud_phones cp on cp.id = s.phone_id
      join public.profiles u on u.id = s.user_id
      left join public.real_devices d on d.id = cp.real_device
      where cp.real_device is not null
        and coalesce(u.role, '') <> 'admin'
        and s.amount > 0
      group by cp.real_device, d.label, cp.name
    ) z;

  select coalesce(jsonb_agg(row_to_json(z)), '[]'::jsonb)
    into v_recent
    from (
      select
        s.created_at as at,
        coalesce(u.username, u.email, '?') as user,
        s.kind,
        coalesce(d.label, cp.name, m.name, '?') as item,
        s.days,
        s.amount as amt
      from public.cp_sales s
      join public.cloud_phones cp on cp.id = s.phone_id
      join public.profiles u on u.id = s.user_id
      left join public.real_devices d on d.id = cp.real_device
      left join public.real_models m on m.id = cp.real_model
      where cp.real_device is not null
        and coalesce(u.role, '') <> 'admin'
        and s.amount <> 0
      order by s.created_at desc
      limit 25
    ) z;

  return jsonb_build_object(
    'today', v_today,
    'today_orders', v_today_n,
    'month', v_month,
    'month_orders', v_month_n,
    'prev', v_prev,
    'total', v_total,
    'paid_orders', v_paid_n,
    'new_amt', v_new_amt,
    'new_cnt', v_new_n,
    'renew_amt', v_ren_amt,
    'renew_cnt', v_ren_n,
    'trial_paid_cnt', v_tp_n,
    'trial_free_cnt', v_tf_n,
    'refund_amt', v_ref_amt,
    'refund_cnt', v_ref_n,
    'by_model', v_by_model,
    'by_device', v_by_device,
    'recent', v_recent
  );
end $function$;

revoke all on function public.admin_real_revenue(integer) from public;
revoke all on function public.admin_real_revenue(integer) from anon;
grant execute on function public.admin_real_revenue(integer) to authenticated;

-- ---------- 4. Mốc an toàn cho web (settings.data.real_rev_v = 100) ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"real_rev_v": 100}'::jsonb
 where id = 1;

notify pgrst, 'reload schema';
