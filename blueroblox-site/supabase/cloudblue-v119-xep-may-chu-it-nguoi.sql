-- =====================================================================================================
-- CloudBlue v119 (25/12/2026) — XẾP ĐƠN MÁY ẢO VÀO MÁY CHỦ ÍT NGƯỜI NHẤT (#65)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Mọi đơn máy ảo mới ở trạng thái 'pending' chưa gắn máy chủ (khách mua, máy thử, quà CH Play,
--   đổi Android, đổi máy chủ) được tự động gán sẵn vào máy chủ ÍT NGƯỜI NHẤT còn khoẻ + còn chỗ.
--   - Chỉ THÊM 2 hàm mới (_cp_place_pick, _cp_place_ins) và 1 trigger BEFORE INSERT (zz_cp_place).
--   - KHÔNG sửa / drop bất kỳ hàm đang chạy nào (_cp_rooms, _cp_fit_ok, _cp_fit_ins…).
--   - Nếu không tìm được máy chủ phù hợp hoặc có lỗi bất ngờ → giữ node = null để dịch vụ máy chủ
--     tự giành đơn như cũ, KHÔNG bao giờ làm hỏng đơn của khách.
--
-- CÔNG TẮC TẮT KHẨN CẤP:
--   update settings set data = data || '{"cp_place_off": true}' where id = 1;
--   (Bật lại: update public.settings set data = coalesce(data, '{}'::jsonb) - 'cp_place_off' where id = 1;)
--
-- CHỈNH NGƯỠNG (settings.data.cp_place):
--   Mặc định: cp_place = {"cpu_max":70,"lag_max":30}
--   - cpu_max: kẹp trong khoảng 30..95 (so sánh cpu_avg5 < cpu_max)
--   - lag_max: kẹp trong khoảng 0..40  (so sánh lag_pen <= lag_max)
--   Ví dụ đổi ngưỡng:
--     update public.settings
--        set data = coalesce(data, '{}'::jsonb) || '{"cp_place":{"cpu_max":70,"lag_max":30}}'::jsonb
--      where id = 1;
--
-- Kiểm sau khi chạy:
--   select data->'cp_place_v' v, data->'cp_place_off' off, data->'cp_place' cfg
--     from public.settings where id = 1; -- v = 119
--   select tgrelid::regclass tbl, tgname from pg_trigger
--    where tgrelid = 'public.cloud_phones'::regclass and tgname = 'zz_cp_place' and not tgisinternal;
--   Bài kiểm đầy đủ (tự hoàn tác): cloudblue-v119-kiem-thu.sql
--
-- Gỡ trigger nếu cần (KHÔNG đụng _cp_rooms / _cp_fit_*):
--   drop trigger if exists zz_cp_place on public.cloud_phones;
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'cp_place_v' where id = 1;
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

-- ---------- 1. Chọn máy chủ ít người nhất còn khoẻ + còn chỗ ----------
create or replace function public._cp_place_pick(
  p_android text,
  p_ram numeric,
  p_cpu numeric,
  p_avoid text default null,
  p_self uuid default null
)
returns text
language plpgsql
stable
security definer
set search_path = public, pg_temp
as $function$
-- v119: chọn máy chủ phù hợp nhất (ít người dùng nhất → % đã cấp thấp nhất → lag_pen thấp nhất → id)
declare
  v_cfg     jsonb := '{}'::jsonb;
  v_txt     text;
  v_cpu_max numeric := 70;
  v_lag_max numeric := 30;
  v_node    text := null;
begin
  select case when jsonb_typeof(s.data->'cp_place') = 'object' then s.data->'cp_place' else '{}'::jsonb end
    into v_cfg
    from public.settings s
   where s.id = 1;
  v_cfg := coalesce(v_cfg, '{}'::jsonb);

  v_txt := trim(coalesce(v_cfg->>'cpu_max', ''));
  if v_txt ~ '^[0-9]+(\.[0-9]+)?$' then
    v_cpu_max := least(95::numeric, greatest(30::numeric, v_txt::numeric));
  end if;

  v_txt := trim(coalesce(v_cfg->>'lag_max', ''));
  if v_txt ~ '^[0-9]+(\.[0-9]+)?$' then
    v_lag_max := least(40::numeric, greatest(0::numeric, v_txt::numeric));
  end if;

  select c.id into v_node
    from (
      select
        n.id,
        n.alloc_ram,
        n.cap_ram,
        n.alloc_cpu,
        n.cap_cpu,
        case when trim(coalesce(n.metrics->>'cpu_avg5', '')) ~ '^[0-9]+(\.[0-9]+)?$'
             then trim(n.metrics->>'cpu_avg5')::numeric else 0::numeric end as cpu_avg5,
        case when trim(coalesce(n.metrics->>'cpu_hot5', '')) ~ '^[0-9]+(\.[0-9]+)?$'
             then trim(n.metrics->>'cpu_hot5')::numeric else 0::numeric end as cpu_hot5,
        case when trim(coalesce(n.metrics->>'lag_pen', '')) ~ '^[0-9]+(\.[0-9]+)?$'
             then trim(n.metrics->>'lag_pen')::numeric else 0::numeric end as lag_pen
      from public._cp_rooms(p_android, p_self) x
      join public.cloud_nodes n on n.id = x.node
      where x.room_ram >= coalesce(p_ram, 0)
        and x.room_cpu >= coalesce(p_cpu, 0)
        and n.paused_at is null
        and (p_avoid is null or n.id <> p_avoid)
        and lower(coalesce(n.metrics->>'cpu_busy', '')) <> 'true'
        and lower(coalesce(n.metrics->>'ram_busy', '')) <> 'true'
        and lower(coalesce(n.metrics->'autopause'->>'hold', '')) <> 'true'
    ) c
   where c.cpu_avg5 < v_cpu_max
     and c.cpu_hot5 < 98
     and c.lag_pen <= v_lag_max
   order by
     (select count(distinct p.user_id)
        from public.cloud_phones p
       where p.node = c.id
         and p.status in ('pending', 'creating', 'active')
         and p.real_device is null
         and p.id is distinct from p_self) asc,
     case
       when coalesce(c.cap_ram, 0) <= 0 or coalesce(c.cap_cpu, 0) <= 0 then 100::numeric
       else 100::numeric * greatest(
         coalesce(c.alloc_ram, 0)::numeric / c.cap_ram::numeric,
         coalesce(c.alloc_cpu, 0)::numeric / c.cap_cpu::numeric
       )
     end asc,
     c.lag_pen asc,
     c.id asc
   limit 1;

  return v_node;
end
$function$;
revoke all on function public._cp_place_pick(text, numeric, numeric, text, uuid) from public, anon, authenticated;

-- ---------- 2. Trigger BEFORE INSERT tự gán máy chủ cho đơn máy ảo mới ----------
create or replace function public._cp_place_ins()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
-- v119: tự gán new.node cho đơn pending máy ảo chưa có node; mọi lỗi đều bỏ qua để không hỏng đơn
declare
  v_off text;
begin
  if new.status = 'pending' and new.node is null and new.real_device is null then
    select lower(trim(coalesce(s.data->>'cp_place_off', '')))
      into v_off
      from public.settings s
     where s.id = 1;
    if coalesce(v_off, '') in ('true', '1') then
      return new;
    end if;
    new.node := public._cp_place_pick(new.android, new.ram, new.cpu, new.avoid_node, new.id);
  end if;
  return new;
exception when others then
  return new;
end
$function$;
revoke all on function public._cp_place_ins() from public, anon, authenticated;

-- Đặt tên zz_cp_place (sau zz_cp_fit theo thứ tự bảng chữ cái) để kiểm còn chỗ trước rồi mới gán máy chủ
drop trigger if exists zz_cp_place on public.cloud_phones;
create trigger zz_cp_place
  before insert on public.cloud_phones
  for each row execute function public._cp_place_ins();

-- ---------- 3. Dấu phiên bản ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('cp_place_v', 119)
 where id = 1;

commit;
notify pgrst, 'reload schema';
