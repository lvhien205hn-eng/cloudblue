-- =====================================================================================================
-- CloudBlue v102 — FILE KIỂM THỬ (CHỈ ĐỌC — KHÔNG SỬA DỮ LIỆU)
--   Chạy trên Supabase SQL Editor SAU KHI chạy cloudblue-v102-bot-gac-nang-cap.sql.
--   1. Kiểm đủ bảng, hàm, chỉ mục, dấu settings.data.sec_v = 102.
--   2. Mô phỏng luật v102 trên money_log 60 ngày gần nhất → đếm số dòng "sẽ khoá" theo via (kỳ vọng 0).
--   3. Kiểm riêng 6 lượt bot khoá nhầm ngày 14/12 và 16/12 phải ra "hợp lệ (hoa hồng)".
-- =====================================================================================================

-- 1. Kiểm tra đủ đối tượng v102
select 'settings.sec_v' as check_item,
       coalesce(data->>'sec_v', 'NULL') as got,
       (coalesce(data->>'sec_v', '') = '102') as ok
  from public.settings where id = 1
union all
select 'table money_via_ok',
       (select count(*)::text || ' dòng' from public.money_via_ok),
       (to_regclass('public.money_via_ok') is not null and (select count(*) from public.money_via_ok) >= 38)
union all
select 'rls money_via_ok',
       (select relrowsecurity::text from pg_class where oid = 'public.money_via_ok'::regclass),
       coalesce((select relrowsecurity from pg_class where oid = 'public.money_via_ok'::regclass), false)
union all
select 'index topups_bank_ref_done_uq',
       coalesce(to_regclass('public.topups_bank_ref_done_uq')::text, 'CHƯA CÓ (có bank_ref trùng?)'),
       (to_regclass('public.topups_bank_ref_done_uq') is not null)
union all
select 'fn ' || p.proname,
       case when position('v102' in pg_get_functiondef(p.oid)) > 0 then 'v102 OK' else 'BẢN CŨ' end,
       (position('v102' in pg_get_functiondef(p.oid)) > 0)
  from pg_proc p
 where p.pronamespace = 'public'::regnamespace
   and p.proname in ('_money_ok_via', 'admin_money_via_list', 'admin_money_via_set', '_sec_money_trg', 'sec_watch', 'cloudphone_upgrade_fail')
order by 1;

-- 2. Mô phỏng luật v102 trên money_log 60 ngày gần nhất (CHỈ ĐỌC)
with eval as (
  select
    m.id,
    m.at,
    m.user_id,
    m.actor,
    m.role,
    m.via,
    m.delta,
    (m.role in ('authenticated', 'anon')
      and not exists (select 1 from public.profiles a where a.id = m.actor and a.role = 'admin' and not a.locked)) as is_cust,
    coalesce((select -sum(x.delta) from public.money_log x
               where x.user_id = m.actor and x.field = 'balance' and x.delta < 0 and x.at = m.at), 0) as spend,
    coalesce((select sum(x.delta) from public.money_log x
               where x.user_id = m.user_id and x.field = 'balance' and x.at = m.at), 0) as net_self,
    exists (select 1 from public.ref_commissions rc
             where rc.referrer_id = m.user_id and rc.referee_id = m.actor and rc.amount = m.delta
               and rc.created_at between m.at - interval '2 minutes' and m.at + interval '2 minutes') as has_ref,
    exists (select 1 from public.money_via_ok v where v.via = coalesce(m.via, '') and v.kind = 'self') as self_ok
  from public.money_log m
  where m.field = 'balance'
    and m.delta > 0
    and m.at >= now() - interval '60 days'
),
verdict as (
  select
    e.*,
    case
      when not e.is_cust then 'không khoá (hệ thống/admin)'
      when e.actor is not null and e.user_id <> e.actor then
        case
          when coalesce(e.via, '') not like 'sql:%'
               and e.has_ref and e.spend > 0
               and e.delta <= ceil(e.spend * (public._ref_pct() + 1) / 100.0)::bigint + 1
          then 'hợp lệ (hoa hồng)'
          else 'SẼ KHOÁ (cộng cho người khác bất thường)'
        end
      else
        case
          when coalesce(e.via, '') like 'sql:%' or (e.net_self > 0 and not e.self_ok)
          then 'SẼ KHOÁ (tự cộng cho mình)'
          else 'hợp lệ (hoàn / self ok)'
        end
    end as kq
  from eval e
)
select coalesce(via, '(null)') as via,
       kq,
       count(*) as so_dong,
       sum(delta) as tong_tien
  from verdict
 group by 1, 2
 order by (kq like 'SẼ KHOÁ%') desc, so_dong desc;

-- 3. Kiểm riêng các lượt bot khoá ngày 14/12 và 16/12 (kỳ vọng 100% ra 'hợp lệ (hoa hồng)')
with bl as (
  select distinct user_id, at, reason
    from public.ban_log
   where action = 'auto-ban'
     and at >= '2026-12-14 00:00:00+07'::timestamptz
     and at <  '2026-12-17 00:00:00+07'::timestamptz
)
select
  m.id as log_id,
  m.at at time zone 'Asia/Ho_Chi_Minh' as luc_vn,
  p.username as nguoi_nhan,
  a.username as nguoi_mua,
  m.via,
  m.delta,
  coalesce((select -sum(x.delta) from public.money_log x
             where x.user_id = m.actor and x.field = 'balance' and x.delta < 0 and x.at = m.at), 0) as spend,
  exists (select 1 from public.ref_commissions rc
           where rc.referrer_id = m.user_id and rc.referee_id = m.actor and rc.amount = m.delta
             and rc.created_at between m.at - interval '2 minutes' and m.at + interval '2 minutes') as co_ref_row,
  case
    when m.actor is not null and m.user_id <> m.actor
         and coalesce(m.via, '') not like 'sql:%'
         and exists (select 1 from public.ref_commissions rc
                      where rc.referrer_id = m.user_id and rc.referee_id = m.actor and rc.amount = m.delta
                        and rc.created_at between m.at - interval '2 minutes' and m.at + interval '2 minutes')
         and m.delta <= ceil(coalesce((select -sum(x.delta) from public.money_log x
                                        where x.user_id = m.actor and x.field = 'balance' and x.delta < 0 and x.at = m.at), 0)
                             * (public._ref_pct() + 1) / 100.0)::bigint + 1
    then 'hợp lệ'
    else 'CÒN KHOÁ — KIỂM TRA LẠI'
  end as kq_v102
from public.money_log m
left join public.profiles p on p.id = m.user_id
left join public.profiles a on a.id = m.actor
where m.field = 'balance'
  and m.delta > 0
  and m.at >= '2026-12-14 00:00:00+07'::timestamptz
  and m.at <  '2026-12-17 00:00:00+07'::timestamptz
  and (m.user_id in (select user_id from bl) or m.actor in (select user_id from bl))
order by m.at;
