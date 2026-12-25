-- =====================================================================================================
-- CloudBlue v117 (25/12/2026) — CHẶN CHIA SẺ / CHUYỂN NHƯỢNG MÁY DÙNG THỬ CH PLAY
-- -----------------------------------------------------------------------------------------------------
-- App CH Play đang thử kín: chủ shop chặn « chia sẻ máy » và « chuyển nhượng (tặng máy) » để khách không
-- đem máy đi lừa đảo. App CH Play mới ẩn nút (Api.playNoShare). File này chặn phía máy chủ cho MÁY DÙNG THỬ
-- CH PLAY (quà miễn phí v111, nhận biết qua play_trials.phone_id — kể cả máy mới sau « Đổi Android / máy chủ »
-- theo chuỗi cloud_phones.replaces), để khách không vòng qua web hay app CH Play cũ.
--
-- CHỈ THÊM 1 hàm + 1 trigger. KHÔNG sửa cp_share_create / cp_share_claim / bảng nào.
-- Trigger BEFORE INSERT trên cloud_phone_shares → báo lỗi « … (PLAY_FREE_NO_SHARE) » cho cả mã chia sẻ lẫn
-- mã chuyển nhượng. Máy thường (không phải quà dùng thử) KHÔNG bị ảnh hưởng.
--
-- CÔNG TẮC (chung với app CH Play): settings.data.play_share
--   thiếu / false / không phải boolean → CHẶN (mặc định).
--   Mở lại khi lên CH Play chính thức (app CH Play hiện lại nút, máy chủ cho chia sẻ máy dùng thử):
--     update public.settings set data = data || '{"play_share": true}'::jsonb where id = 1;
--
-- Kiểm sau khi chạy:
--   select data->'play_share_v' v, data->'play_share' sw from public.settings where id = 1;   -- v = 117
--   select tgname from pg_trigger where tgrelid = 'public.cloud_phone_shares'::regclass and not tgisinternal;
--   Bài kiểm đầy đủ (tự hoàn tác): cloudblue-v117-kiem-thu.sql
--
-- Gỡ hẳn:
--   drop trigger if exists zz_play_share_guard on public.cloud_phone_shares;
--   drop function if exists public._play_share_guard();
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'play_share_v' where id = 1;
--
-- Chạy lại nhiều lần an toàn.
-- =====================================================================================================

begin;

create or replace function public._play_share_guard()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
-- v117: máy dùng thử CH Play (play_trials.phone_id, kể cả sau đổi máy) không tạo được mã chia sẻ / chuyển nhượng
declare
  v_on  boolean := false;
  v_hit boolean := false;
begin
  select case when jsonb_typeof(s.data->'play_share') = 'boolean' then (s.data->'play_share')::boolean else false end
    into v_on
    from public.settings s
   where s.id = 1;
  if coalesce(v_on, false) then
    return new;
  end if;
  if new.phone_id is null then
    return new;
  end if;

  with recursive ch(id, depth, path) as (
    select new.phone_id, 0, array[new.phone_id]
    union all
    select c.replaces, ch.depth + 1, ch.path || c.replaces
      from ch
      join public.cloud_phones c on c.id = ch.id
     where c.replaces is not null
       and ch.depth < 20
       and not (c.replaces = any(ch.path))
  )
  select exists (select 1 from public.play_trials t where t.phone_id in (select ch.id from ch))
    into v_hit;

  if v_hit then
    raise exception using errcode = 'P0001',
      message = 'Máy dùng thử nhận từ app CH Play không chia sẻ / chuyển nhượng được. (PLAY_FREE_NO_SHARE)';
  end if;
  return new;
end
$function$;

revoke all on function public._play_share_guard() from public, anon, authenticated;

drop trigger if exists zz_play_share_guard on public.cloud_phone_shares;
create trigger zz_play_share_guard
  before insert on public.cloud_phone_shares
  for each row execute function public._play_share_guard();

update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('play_share_v', 117)
 where id = 1;

commit;
notify pgrst, 'reload schema';
