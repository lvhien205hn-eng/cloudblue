-- =====================================================================================================
-- CloudBlue v108 (18/12/2026) — #287 · Doanh thu MÁY THẬT bị ghi ĐÔI (không phải bị hack)
--
-- Gốc lỗi: realphone_order() chèn máy vào cloud_phones → trigger _cp_after_insert TỰ ghi 1 dòng cp_sales
--   ('new', base NULL), rồi realphone_order() LẠI tự ghi thêm 1 dòng cp_sales ('new', có base/promo/blue).
--   ⇒ mỗi đơn thuê máy thật = 2 dòng doanh thu (khách chỉ bị trừ tiền 1 lần — đã đối chiếu money_log).
--   Từ 05/12 tới 18/12: 72 đơn, báo thừa 4.585.538đ; cp_rev_win (doanh thu theo máy chủ) thừa 56 dòng.
--
-- Sửa:
--   1. _cp_after_insert: BỎ QUA máy thật đặt qua realphone_order (cờ cb.real_ok = '1', không phải thuê thử)
--      vì hàm đó tự ghi dòng đầy đủ hơn. Máy thật THUÊ THỬ (real_test / trial_hours) vẫn ghi như cũ.
--   2. Sao lưu trong DB (bảng zz_bak_v108_*) rồi xoá 72 dòng trùng (dòng base NULL do trigger) + 56 dòng cp_rev_win đi kèm.
--      cp_sales không có khoá ngoại / trigger khi xoá ⇒ xoá an toàn. Khôi phục: insert lại từ zz_bak_v108_*.
--   3. KHÔNG thu hồi 3 hoa hồng (20.780đ) + 7 lần hoàn Blue (21.500) đã trả theo dòng trùng — số nhỏ, khách không có lỗi.
-- Chạy lại nhiều lần được (idempotent).  -- run108
-- =====================================================================================================
begin;

create or replace function public._cp_after_insert()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
begin
  -- v108: realphone_order tự ghi dòng doanh thu (có base/promo/blue) → không ghi thêm ở đây (tránh ghi đôi)
  if new.real_device is not null and current_setting('cb.real_ok', true) = '1'
     and not coalesce(new.real_test, false) and coalesce(new.trial_hours, 0) = 0 then
    return null;
  end if;
  insert into cp_sales(created_at, user_id, phone_id, kind, android, ram, cpu, days, amount, blue)
  values (new.created_at, new.user_id, new.id,
          case when new.replaces is not null then 'switch'
               when new.is_free then 'free'
               when new.promo_red is not null and coalesce(new.paid, 0) = 0 and coalesce(new.blue_paid, 0) = 0 then 'gift'
               else 'new' end,
          new.android, new.ram, new.cpu, new.days, coalesce(new.paid, 0), coalesce(new.blue_paid, 0));
  return null;
end $function$;

-- Danh sách dòng trùng: trong nhóm (phone_id, created_at, kind) có ≥2 dòng, dòng base NULL id nhỏ nhất là dòng trigger
create temp table _v108_dup on commit drop as
select g.ids[1] as trig_id
  from (select array_agg(id order by id) ids
          from public.cp_sales
         group by phone_id, created_at, kind
        having count(*) > 1) g
  join public.cp_sales s on s.id = g.ids[1]
 where s.base is null
   and exists (select 1 from public.cp_sales o where o.id = any(g.ids[2:]) and o.base is not null);

create table if not exists public.zz_bak_v108_cp_sales as select * from public.cp_sales with no data;
create table if not exists public.zz_bak_v108_cp_rev_win as select * from public.cp_rev_win with no data;
insert into public.zz_bak_v108_cp_sales select s.* from public.cp_sales s join _v108_dup d on d.trig_id = s.id
  where not exists (select 1 from public.zz_bak_v108_cp_sales b where b.id = s.id);
insert into public.zz_bak_v108_cp_rev_win select w.* from public.cp_rev_win w join _v108_dup d on d.trig_id = w.sale_id
  where not exists (select 1 from public.zz_bak_v108_cp_rev_win b where b.id = w.id);
revoke all on public.zz_bak_v108_cp_sales, public.zz_bak_v108_cp_rev_win from anon, authenticated;

delete from public.cp_rev_win w using _v108_dup d where w.sale_id = d.trig_id;
delete from public.cp_sales s using _v108_dup d where s.id = d.trig_id;

update public.settings set data = jsonb_set(coalesce(data, '{}'::jsonb), '{sales_dup_fix_v}', '108'::jsonb) where id = 1;
commit;
notify pgrst, 'reload schema';

-- Kiểm sau khi chạy (phải ra 0 nhóm trùng, backup 72 + 56):
--   select count(*) from (select 1 from cp_sales group by phone_id, created_at, kind having count(*) > 1) z;
--   select (select count(*) from zz_bak_v108_cp_sales) bak_sales, (select count(*) from zz_bak_v108_cp_rev_win) bak_win;
