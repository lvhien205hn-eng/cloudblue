-- =====================================================================================================
-- CloudBlue v118 (25/12/2026) — QUÀ MÁY DÙNG THỬ CH PLAY: BẮT BUỘC HOÀN TẤT ĐỦ CÁC BƯỚC
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Khách nhận quà máy dùng thử CH Play (cloudphone_play_trial → insert public.play_trials) BẮT BUỘC
--   phải hoàn tất đủ các bước ở cloudblue.vn/#thu-chplay (play_testers.status = 'joined': gửi Gmail →
--   chờ shop duyệt → bấm « 1. Tham gia thử » → « 2. Cài app » → bấm « 3. Tôi đã tham gia & cài app »).
--   - Thêm hàm nội bộ _play_trial_need_joined() đọc công tắc need_joined (mặc định bật).
--   - Thêm hàm + trigger BEFORE INSERT zz_play_trial_steps trên public.play_trials chặn nhận máy sớm
--     (admin bỏ qua) với mã lỗi (PT_NEED_STEPS).
--   - Cập nhật play_trial_status() giữ nguyên công thức v_ok của v111, bổ sung steps_ok, me.tester,
--     me.steps_ok và lời nhắc rõ các bước khi khách chưa 'joined'.
--   - Tạm khoá các máy quà dùng thử đã phát sớm khi khách chưa 'joined' (dấu lock_reason bắt đầu bằng
--     « Quà dùng thử CH Play: ») để máy chủ điện thoại tạm tắt máy, không mất dữ liệu.
--   - Thêm hàm + trigger AFTER UPDATE zz_play_trial_unlock trên public.play_testers: tự mở khoá lại
--     các máy có dấu « Quà dùng thử CH Play: » ngay khi khách chuyển sang status = 'joined'.
--
-- CÔNG TẮC: settings.data.play_trial.need_joined
--   Thiếu / null / chuỗi / không phải boolean → BẬT điều kiện (mặc định, trả true).
--   Chỉ TẮT điều kiện khi đặt đúng jsonb boolean false:
--     update public.settings set data = jsonb_set(data, '{play_trial,need_joined}', 'false'::jsonb) where id = 1;
--
-- Kiểm sau khi chạy:
--   select data->'play_trial_steps_v' v, data->'play_trial'->'need_joined' sw from public.settings where id = 1; -- v = 118
--   select tgrelid::regclass tbl, tgname from pg_trigger
--    where tgname in ('zz_play_trial_steps', 'zz_play_trial_unlock') and not tgisinternal;
--   select count(*) from public.cloud_phones where locked and lock_reason like 'Quà dùng thử CH Play:%';
--   Bài kiểm đầy đủ (tự hoàn tác): cloudblue-v118-kiem-thu.sql
--
-- Gỡ hẳn (nếu cần):
--   drop trigger if exists zz_play_trial_steps on public.play_trials;
--   drop trigger if exists zz_play_trial_unlock on public.play_testers;
--   drop function if exists public._play_trial_steps_guard();
--   drop function if exists public._play_trial_unlock_on_joined();
--   drop function if exists public._play_trial_need_joined();
--   -- Chạy lại thân hàm public.play_trial_status() trong cloudblue-v111-dung-thu-ch-play.sql
--   update public.cloud_phones
--      set locked = false, locked_until = null, lock_reason = null
--    where locked and lock_reason like 'Quà dùng thử CH Play:%';
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'play_trial_steps_v' where id = 1;
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

-- ---------- 1. Hàm nội bộ đọc công tắc need_joined (chỉ false khi là jsonb boolean false) ----------
create or replace function public._play_trial_need_joined()
returns boolean
language sql
stable
security definer
set search_path = public, pg_temp
as $function$
  -- v118: trả false CHỈ KHI settings.data.play_trial.need_joined là jsonb boolean false; mọi trường hợp khác trả true
  select case
    when jsonb_typeof(c.cfg->'need_joined') = 'boolean' then (c.cfg->'need_joined')::boolean
    else true
  end
  from (select public._play_trial_cfg() as cfg) c
$function$;
revoke all on function public._play_trial_need_joined() from public, anon, authenticated;

-- ---------- 2. Hàm + trigger BEFORE INSERT trên play_trials chặn nhận máy khi chưa 'joined' ----------
create or replace function public._play_trial_steps_guard()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
-- v118: bắt buộc khách đã hoàn tất đủ các bước ở cloudblue.vn/#thu-chplay (play_testers.status = 'joined')
declare
  v_adm boolean := false;
begin
  if not public._play_trial_need_joined() then
    return new;
  end if;

  begin
    v_adm := coalesce(public.is_admin(), false);
  exception when others then
    v_adm := false;
  end;
  if v_adm then
    return new;
  end if;

  if exists (select 1 from public.play_testers p where p.user_id = new.user_id and p.status = 'joined') then
    return new;
  end if;

  raise exception using errcode = 'P0001',
    message = 'Bạn cần làm đủ các bước ở cloudblue.vn/#thu-chplay rồi mới nhận được máy: gửi Gmail → chờ shop duyệt → bấm « 1. Tham gia thử » → « 2. Cài app » → bấm « 3. Tôi đã tham gia & cài app ». (PT_NEED_STEPS)';
end
$function$;
revoke all on function public._play_trial_steps_guard() from public, anon, authenticated;

drop trigger if exists zz_play_trial_steps on public.play_trials;
create trigger zz_play_trial_steps
  before insert on public.play_trials
  for each row execute function public._play_trial_steps_guard();

-- ---------- 3. Cập nhật RPC play_trial_status() (giữ nguyên thân + công thức v_ok của v111) ----------
create or replace function public.play_trial_status()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  t jsonb;
  v_on boolean := false;
  v_days int := 14;
  v_ram int := 5;
  v_cpu int := 8;
  v_android text := '12';
  v_max int := 25;
  v_min_topup bigint := 0;
  v_note text := '';
  v_note_en text := '';
  v_taken int := 0;
  v_left int := 0;
  v_uid uuid := auth.uid();
  v_dev text := '';
  v_claimed boolean := false;
  v_dev_claimed boolean := false;
  v_topup bigint := 0;
  v_topup_ok boolean := false;
  v_need boolean := public._play_trial_need_joined();
  v_tester text := 'none';
  v_steps_ok boolean := false;
  v_me jsonb := null;
  v_ok boolean := false;
  n int;
  nb bigint;
  s text;
begin
  t := public._play_trial_cfg();
  v_on := coalesce(t->>'on', '') = 'true';

  if coalesce(t->>'days', '') ~ '^[0-9]{1,3}$' then
    n := (t->>'days')::int;
    if n between 1 and 60 then v_days := n; end if;
  end if;
  if coalesce(t->>'ram', '') ~ '^[0-9]{1,3}$' then
    n := (t->>'ram')::int;
    if n between 1 and 64 then v_ram := n; end if;
  end if;
  if coalesce(t->>'cpu', '') ~ '^[0-9]{1,3}$' then
    n := (t->>'cpu')::int;
    if n between 1 and 32 then v_cpu := n; end if;
  end if;
  s := trim(coalesce(t->>'android', ''));
  if s ~ '^[0-9]{1,2}$' then
    v_android := s;
  end if;
  if coalesce(t->>'max_total', '') ~ '^[0-9]{1,4}$' then
    n := (t->>'max_total')::int;
    if n between 0 and 1000 then v_max := n; end if;
  end if;
  if coalesce(t->>'min_topup', '') ~ '^[0-9]{1,9}$' then
    nb := (t->>'min_topup')::bigint;
    if nb between 0 and 100000000 then v_min_topup := nb; end if;
  end if;
  v_note    := left(coalesce(t->>'note', ''), 160);
  v_note_en := left(coalesce(t->>'note_en', ''), 160);

  select count(*)::int into v_taken from public.play_trials;
  v_left := greatest(0, v_max - v_taken);

  if v_uid is not null then
    select exists(select 1 from public.play_trials where user_id = v_uid) into v_claimed;
    v_dev := lower(trim(coalesce(public._play_trial_hdr('x-cb-dev'), '')));
    if v_dev ~ '^a-[0-9a-f]{32}$' then
      select exists(select 1 from public.play_trials where dev = v_dev) into v_dev_claimed;
    end if;
    select coalesce(sum(tp.amount), 0)::bigint into v_topup
      from public.topups tp
     where tp.user_id = v_uid and tp.status = 'done';
    v_topup_ok := v_topup >= v_min_topup;
    select coalesce((select p.status from public.play_testers p where p.user_id = v_uid), 'none') into v_tester;
    v_steps_ok := (not v_need) or v_tester = 'joined';
    v_me := jsonb_build_object(
      'tester', v_tester,
      'steps_ok', v_steps_ok,
      'claimed', v_claimed,
      'dev_claimed', v_dev_claimed,
      'topup', v_topup,
      'topup_ok', v_topup_ok
    );
  end if;

  if v_uid is not null and not v_steps_ok then
    v_note    := 'Cần làm đủ các bước ở cloudblue.vn/#thu-chplay rồi mới nhận được máy: gửi Gmail → chờ shop duyệt → « 1. Tham gia thử » → « 2. Cài app » → bấm « 3. Tôi đã tham gia & cài app ».';
    v_note_en := 'Finish every step at cloudblue.vn/#thu-chplay first: send your Gmail → wait for approval → « 1. Join test » → « 2. Install app » → tap « 3. I joined & installed ».';
  end if;

  v_ok := v_on and v_left > 0 and v_uid is not null and not v_claimed and not v_dev_claimed and v_topup_ok;

  return jsonb_build_object(
    'v', 118,
    'on', v_on,
    'days', v_days,
    'ram', v_ram,
    'cpu', v_cpu,
    'android', v_android,
    'max_total', v_max,
    'taken', v_taken,
    'left', v_left,
    'min_topup', v_min_topup,
    'note', v_note,
    'note_en', v_note_en,
    'me', v_me,
    'steps_ok', v_steps_ok,
    'ok', v_ok
  );
end $function$;
revoke all on function public.play_trial_status() from public;
revoke all on function public.play_trial_status() from anon;
grant execute on function public.play_trial_status() to authenticated;

-- ---------- 4. Tạm khoá các máy quà dùng thử đã phát sớm khi khách chưa 'joined' ----------
update public.cloud_phones c
   set locked = true, locked_until = null,
       lock_reason = 'Quà dùng thử CH Play: làm đủ các bước ở cloudblue.vn/#thu-chplay (bấm « 3. Tôi đã tham gia & cài app ») để mở máy'
 where c.id in (select t.phone_id from public.play_trials t
                 where t.phone_id is not null
                   and not exists (select 1 from public.play_testers p where p.user_id = t.user_id and p.status = 'joined'))
   and c.status in ('pending', 'creating', 'active')
   and not coalesce(c.locked, false);

-- ---------- 5. Tự mở khoá máy khi khách xác nhận đủ bước (play_testers.status → 'joined') ----------
create or replace function public._play_trial_unlock_on_joined()
returns trigger
language plpgsql
security definer
set search_path = public, pg_temp
as $function$
begin
  -- v118: mở khoá tự động cho máy quà dùng thử bị tạm khoá khi khách chuyển sang 'joined'
  update public.cloud_phones c
     set locked = false, locked_until = null, lock_reason = null
   where c.locked
     and c.lock_reason like 'Quà dùng thử CH Play:%'
     and c.id in (select t.phone_id from public.play_trials t where t.user_id = new.user_id and t.phone_id is not null);
  return new;
end
$function$;
revoke all on function public._play_trial_unlock_on_joined() from public, anon, authenticated;

drop trigger if exists zz_play_trial_unlock on public.play_testers;
create trigger zz_play_trial_unlock
  after update of status on public.play_testers
  for each row
  when (new.status = 'joined' and old.status is distinct from 'joined')
  execute function public._play_trial_unlock_on_joined();

-- ---------- 6. Dấu phiên bản (KHÔNG ghi khoá need_joined) ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('play_trial_steps_v', 118)
 where id = 1;

commit;
notify pgrst, 'reload schema';
