-- =====================================================================================================
-- CloudBlue v111 (24/12/2026) — 🎁 QUÀ NGƯỜI THỬ NGHIỆM CH PLAY (Gói Q2 · #42)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Trong đợt thử nghiệm kín trên CH Play (gói vn.cloudblue.app), MỖI tài khoản VÀ MỖI điện thoại chỉ được
--   nhận 1 máy Blue Plus miễn phí (mặc định 5GB RAM · 8 nhân · Android 12 · 14 ngày · giới hạn tổng 25 suất),
--   chỉ hiện và chỉ nhận được từ app CloudBlue tải trên CH Play.
--
-- Nguyên tắc tách biệt:
--   KHÔNG sửa bảng / hàm đang chạy — chỉ thêm bảng play_trials, 6 hàm, 2 khoá settings.
--   Máy dùng thử nhận biết qua play_trials.phone_id.
--   Máy tạo ra có is_free = false và test_pkg = false để KHÔNG bị xoá hàng loạt khi admin tắt ưu đãi thường.
--
-- Thành phần:
--   1. Bảng public.play_trials(id, user_id, dev, phone_id, at) — lưu vết tài khoản + dấu thiết bị (x-cb-dev)
--      + phone_id đã tạo; bật RLS không policy, thu hồi toàn bộ quyền của public / anon / authenticated.
--   2. Hàm nội bộ _play_trial_cfg() (đọc settings.data.play_trial) và _play_trial_hdr(text) (đọc request.headers).
--   3. RPC play_trial_status() — kiểm trạng thái chương trình + quyền nhận của tài khoản / thiết bị hiện tại.
--   4. RPC cloudphone_play_trial(p_name) — xếp hàng bằng pg_advisory_xact_lock, kiểm gói CH Play (x-cb-pkg),
--      dấu thiết bị (x-cb-dev), chống trùng tài khoản / thiết bị, tổng suất, tổng nạp tối thiểu, chỗ trống máy chủ;
--      KHÔNG trừ số dư; tạo máy pending + ghi dòng play_trials.
--   5. RPC admin_play_trial_list() — chỉ admin (is_admin()), trả {v, cfg, taken, rows (tối đa 200 dòng mới nhất)}.
--   6. RPC admin_play_trial_set(p_cfg) — chỉ admin (is_admin()), kiểm hợp lệ và chỉ ghi khoá settings.data.play_trial.
--   7. Đặt cấu hình mặc định settings.data.play_trial (on = false, chỉ khi chưa có) và settings.data.play_trial_v = 111.
--
-- Chạy lại nhiều lần an toàn (idempotent).
--
-- Kiểm sau khi chạy:
--   select data->'play_trial_v' v, data->'play_trial' cfg from public.settings where id = 1;  -- v = 111
--   select proname, prosecdef from pg_proc where proname in (
--     '_play_trial_cfg','_play_trial_hdr','play_trial_status','cloudphone_play_trial',
--     'admin_play_trial_list','admin_play_trial_set');
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v111-kiem-thu.sql)
--
-- Gỡ (nếu cần):
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'play_trial' - 'play_trial_v' where id = 1;
--   drop function if exists public.admin_play_trial_set(jsonb);
--   drop function if exists public.admin_play_trial_list();
--   drop function if exists public.cloudphone_play_trial(text);
--   drop function if exists public.play_trial_status();
--   drop function if exists public._play_trial_hdr(text);
--   drop function if exists public._play_trial_cfg();
--   drop table if exists public.play_trials;
-- =====================================================================================================

begin;

-- ---------- 1. Bảng lưu lượt nhận (chống spam theo tài khoản + thiết bị) ----------
create table if not exists public.play_trials (
  id bigserial primary key,
  user_id uuid not null,
  dev text not null,              -- dấu thiết bị 'a-<32 hex>' lúc nhận
  phone_id uuid,                  -- cloud_phones.id đã tạo (dùng để nhận biết máy dùng thử)
  at timestamptz not null default now()
);
create index if not exists play_trials_user_idx on public.play_trials(user_id);
create index if not exists play_trials_dev_idx  on public.play_trials(dev);
alter table public.play_trials enable row level security;     -- KHÔNG tạo policy nào
revoke all on table public.play_trials from public, anon, authenticated;
revoke all on sequence public.play_trials_id_seq from public, anon, authenticated;

-- ---------- 2. Hàm nội bộ đọc cấu hình settings.data.play_trial ----------
create or replace function public._play_trial_cfg()
returns jsonb
language sql
stable
security definer
set search_path = public
as $function$
  -- v111: settings.data.play_trial (không phải object → {})
  select coalesce((select case when jsonb_typeof(s.data->'play_trial') = 'object' then s.data->'play_trial' end
                     from public.settings s where s.id = 1), '{}'::jsonb)
$function$;
revoke all on function public._play_trial_cfg() from public;
revoke all on function public._play_trial_cfg() from anon, authenticated;

-- ---------- 3. Hàm nội bộ đọc 1 header từ PostgREST request.headers ----------
create or replace function public._play_trial_hdr(p_key text)
returns text
language plpgsql
stable
security definer
set search_path = public
as $function$
begin
  return coalesce(nullif(current_setting('request.headers', true), ''), '{}')::json ->> lower(p_key);
exception when others then
  return null;
end $function$;
revoke all on function public._play_trial_hdr(text) from public;
revoke all on function public._play_trial_hdr(text) from anon, authenticated;

-- ---------- 4. RPC kiểm trạng thái quà dùng thử CH Play ----------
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
    v_me := jsonb_build_object(
      'claimed', v_claimed,
      'dev_claimed', v_dev_claimed,
      'topup', v_topup,
      'topup_ok', v_topup_ok
    );
  end if;

  v_ok := v_on and v_left > 0 and v_uid is not null and not v_claimed and not v_dev_claimed and v_topup_ok;

  return jsonb_build_object(
    'v', 111,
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
    'ok', v_ok
  );
end $function$;
revoke all on function public.play_trial_status() from public;
revoke all on function public.play_trial_status() from anon;
grant execute on function public.play_trial_status() to authenticated;

-- ---------- 5. RPC nhận máy dùng thử CH Play ----------
create or replace function public.cloudphone_play_trial(p_name text default null)
returns cloud_phones
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  t jsonb;
  me profiles;
  pr cloudphone_pricing;
  st json;
  row cloud_phones;
  v_adm boolean := false;
  v_on boolean := false;
  v_days int := 14;
  v_ram int := 5;
  v_cpu int := 8;
  v_android text := '12';
  v_max int := 25;
  v_min_topup bigint := 0;
  v_pkg text;
  v_dev text;
  v_taken int := 0;
  v_topup bigint := 0;
  v_used int := 0;
  n int;
  nb bigint;
  s text;
begin
  -- 1. Cổng kiểm phiên bản app
  perform _app_gate();

  -- 2. Xếp hàng mọi lượt nhận (chống 2 yêu cầu cùng lúc vượt giới hạn suất / thiết bị)
  perform pg_advisory_xact_lock(hashtext('cb_play_trial'));

  -- 3. Khoá hồ sơ tài khoản
  select * into me from profiles where id = auth.uid() for update;
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;

  -- 4. Đọc cấu hình (giá trị sai kiểu → mặc định)
  t := _play_trial_cfg();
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

  v_adm := is_admin();
  if not v_on and not v_adm then raise exception 'TRIAL_OFF'; end if;

  -- 5. Kiểm header gói CH Play & dấu thiết bị
  v_pkg := trim(coalesce(_play_trial_hdr('x-cb-pkg'), ''));
  v_dev := lower(trim(coalesce(_play_trial_hdr('x-cb-dev'), '')));
  if not v_adm then
    if v_pkg <> 'vn.cloudblue.app' then raise exception 'TRIAL_PLAY_ONLY'; end if;
    if v_dev !~ '^a-[0-9a-f]{32}$' then raise exception 'TRIAL_NO_DEVICE'; end if;
  else
    if v_dev !~ '^a-[0-9a-f]{32}$' then v_dev := 'admin:' || me.id::text; end if;
  end if;

  -- 6. Chống nhận trùng tài khoản / thiết bị (áp cho cả admin để kiểm thật)
  if exists(select 1 from play_trials where user_id = me.id) then raise exception 'TRIAL_USED'; end if;
  if exists(select 1 from play_trials where dev = v_dev) then raise exception 'TRIAL_DEVICE_USED'; end if;

  -- 7. Tổng số suất (áp cho cả admin)
  select count(*)::int into v_taken from play_trials;
  if v_taken >= v_max then raise exception 'TRIAL_FULL'; end if;

  -- 8. Tổng nạp tối thiểu (admin bỏ qua)
  if v_min_topup > 0 and not v_adm then
    select coalesce(sum(tp.amount), 0)::bigint into v_topup
      from topups tp
     where tp.user_id = me.id and tp.status = 'done';
    if v_topup < v_min_topup then raise exception 'TRIAL_TOPUP'; end if;
  end if;

  -- 9. Kiểm máy chủ, tồn kho, giới hạn như v94
  select * into pr from cloudphone_pricing where id = 1;
  if not (v_android = any(string_to_array(replace(coalesce(pr.android_versions, '9'), ' ', ''), ','))) then
    raise exception 'BAD_ANDROID';
  end if;
  st := cloudphone_status(v_android);
  if (st->>'maint')::boolean and not v_adm then raise exception 'MAINTENANCE'; end if;
  if not (st->>'online')::boolean then raise exception 'SERVER_OFFLINE'; end if;
  if coalesce(pr.max_per_user, 0) > 0 and not v_adm then
    select count(*) into v_used from cloud_phones
     where user_id = me.id and status in ('pending', 'creating', 'active', 'expired', 'cancelling');
    if v_used + 1 > pr.max_per_user then raise exception 'MAX_PER_USER'; end if;
  end if;
  if v_ram > (st->>'free_ram')::numeric or v_cpu > (st->>'free_cpu')::numeric then
    raise exception 'OUT_OF_CAPACITY';
  end if;

  select * into pr from cloudphone_pricing where id = 1 for update;
  if pr.stock is not null and pr.stock < 1 and not v_adm then raise exception 'OUT_OF_STOCK'; end if;
  if v_ram < pr.min_ram or v_ram > _and_max(pr, v_android, 'ram') then raise exception 'BAD_RAM'; end if;
  if v_cpu < pr.min_cpu or v_cpu > _and_max(pr, v_android, 'cpu') then raise exception 'BAD_CPU'; end if;

  -- 10. KHÔNG trừ tiền, KHÔNG đổi số dư; chỉ trừ stock nếu có
  if pr.stock is not null then
    update cloudphone_pricing set stock = greatest(stock - 1, 0) where id = 1;
  end if;

  -- 11. Tạo dòng máy (is_free = false, test_pkg = false; nhận biết máy dùng thử qua play_trials.phone_id)
  insert into cloud_phones(user_id, name, ram, cpu, res, fps, days, status, paid, blue_paid, android, is_free, promo_red, test_pkg)
  values (me.id, left(coalesce(nullif(trim(p_name), ''), 'Máy dùng thử ' || v_ram || 'GB'), 34),
          v_ram, v_cpu, '720x1280', 30, v_days, 'pending', 0, 0, v_android, false, null, false)
  returning * into row;

  -- 12. Ghi lượt nhận
  insert into play_trials(user_id, dev, phone_id) values (me.id, v_dev, row.id);
  return row;
end $function$;
revoke all on function public.cloudphone_play_trial(text) from public;
revoke all on function public.cloudphone_play_trial(text) from anon;
grant execute on function public.cloudphone_play_trial(text) to authenticated;

-- ---------- 6. RPC admin xem cấu hình + danh sách đã nhận (200 dòng mới nhất) ----------
create or replace function public.admin_play_trial_list()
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
  v_rows jsonb := '[]'::jsonb;
  n int;
  nb bigint;
  s text;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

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

  select coalesce(jsonb_agg(
    jsonb_build_object(
      'at', x.at,
      'username', x.username,
      'dev', right(x.dev, 6),
      'phone_id', x.phone_id,
      'phone_name', x.phone_name,
      'status', x.status,
      'expires_at', x.expires_at
    )
    order by x.at desc, x.id desc
  ), '[]'::jsonb)
  into v_rows
  from (
    select pt.id, pt.at, pf.username, pt.dev, pt.phone_id,
           cp.name as phone_name, cp.status, cp.expires_at
      from public.play_trials pt
      left join public.profiles pf on pf.id = pt.user_id
      left join public.cloud_phones cp on cp.id = pt.phone_id
     order by pt.at desc, pt.id desc
     limit 200
  ) x;

  return jsonb_build_object(
    'v', 111,
    'cfg', jsonb_build_object(
      'on', v_on,
      'days', v_days,
      'ram', v_ram,
      'cpu', v_cpu,
      'android', v_android,
      'max_total', v_max,
      'min_topup', v_min_topup,
      'note', v_note,
      'note_en', v_note_en
    ),
    'taken', v_taken,
    'rows', v_rows
  );
end $function$;
revoke all on function public.admin_play_trial_list() from public;
revoke all on function public.admin_play_trial_list() from anon;
grant execute on function public.admin_play_trial_list() to authenticated;

-- ---------- 7. RPC admin cập nhật riêng khoá settings.data.play_trial ----------
create or replace function public.admin_play_trial_set(p_cfg jsonb)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  t jsonb;
  pr public.cloudphone_pricing;
  v_on boolean := false;
  v_days int := 14;
  v_ram int := 5;
  v_cpu int := 8;
  v_android text := '12';
  v_max int := 25;
  v_min_topup bigint := 0;
  v_note text := '';
  v_note_en text := '';
  v_new jsonb;
  n int;
  nb bigint;
  s text;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;
  if p_cfg is null or jsonb_typeof(p_cfg) <> 'object' then
    raise exception 'TRIAL_BAD';
  end if;

  -- Lấy cấu hình hiện tại đã chuẩn hoá làm gốc (khoá vắng giữ nguyên giá trị cũ)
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

  -- Kiểm tra từng khoá hợp lệ (khoá lạ bỏ qua)
  if p_cfg ? 'on' then
    if jsonb_typeof(p_cfg->'on') <> 'boolean' then
      raise exception 'TRIAL_BAD';
    end if;
    v_on := (p_cfg->>'on')::boolean;
  end if;

  if p_cfg ? 'days' then
    if jsonb_typeof(p_cfg->'days') <> 'number' or coalesce(p_cfg->>'days', '') !~ '^[0-9]{1,3}$' then
      raise exception 'TRIAL_BAD';
    end if;
    n := (p_cfg->>'days')::int;
    if n < 1 or n > 60 then raise exception 'TRIAL_BAD'; end if;
    v_days := n;
  end if;

  if p_cfg ? 'ram' then
    if jsonb_typeof(p_cfg->'ram') <> 'number' or coalesce(p_cfg->>'ram', '') !~ '^[0-9]{1,3}$' then
      raise exception 'TRIAL_BAD';
    end if;
    n := (p_cfg->>'ram')::int;
    if n < 1 or n > 64 then raise exception 'TRIAL_BAD'; end if;
    v_ram := n;
  end if;

  if p_cfg ? 'cpu' then
    if jsonb_typeof(p_cfg->'cpu') <> 'number' or coalesce(p_cfg->>'cpu', '') !~ '^[0-9]{1,3}$' then
      raise exception 'TRIAL_BAD';
    end if;
    n := (p_cfg->>'cpu')::int;
    if n < 1 or n > 32 then raise exception 'TRIAL_BAD'; end if;
    v_cpu := n;
  end if;

  if p_cfg ? 'android' then
    if jsonb_typeof(p_cfg->'android') <> 'string' then
      raise exception 'TRIAL_BAD';
    end if;
    s := trim(coalesce(p_cfg->>'android', ''));
    if s !~ '^[0-9]{1,2}$' then
      raise exception 'TRIAL_BAD';
    end if;
    select * into pr from public.cloudphone_pricing where id = 1;
    if not found or not (s = any(string_to_array(replace(coalesce(pr.android_versions, '9'), ' ', ''), ','))) then
      raise exception 'TRIAL_BAD';
    end if;
    v_android := s;
  end if;

  if p_cfg ? 'max_total' then
    if jsonb_typeof(p_cfg->'max_total') <> 'number' or coalesce(p_cfg->>'max_total', '') !~ '^[0-9]{1,4}$' then
      raise exception 'TRIAL_BAD';
    end if;
    n := (p_cfg->>'max_total')::int;
    if n < 0 or n > 1000 then raise exception 'TRIAL_BAD'; end if;
    v_max := n;
  end if;

  if p_cfg ? 'min_topup' then
    if jsonb_typeof(p_cfg->'min_topup') <> 'number' or coalesce(p_cfg->>'min_topup', '') !~ '^[0-9]{1,9}$' then
      raise exception 'TRIAL_BAD';
    end if;
    nb := (p_cfg->>'min_topup')::bigint;
    if nb < 0 or nb > 100000000 then raise exception 'TRIAL_BAD'; end if;
    v_min_topup := nb;
  end if;

  if p_cfg ? 'note' then
    if jsonb_typeof(p_cfg->'note') <> 'string' then
      raise exception 'TRIAL_BAD';
    end if;
    v_note := left(trim(p_cfg->>'note'), 160);
  end if;

  if p_cfg ? 'note_en' then
    if jsonb_typeof(p_cfg->'note_en') <> 'string' then
      raise exception 'TRIAL_BAD';
    end if;
    v_note_en := left(trim(p_cfg->>'note_en'), 160);
  end if;

  v_new := jsonb_build_object(
    'on', v_on,
    'days', v_days,
    'ram', v_ram,
    'cpu', v_cpu,
    'android', v_android,
    'max_total', v_max,
    'min_topup', v_min_topup,
    'note', v_note,
    'note_en', v_note_en
  );

  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_trial}', v_new, true)
   where id = 1;

  return v_new;
end $function$;
revoke all on function public.admin_play_trial_set(jsonb) from public;
revoke all on function public.admin_play_trial_set(jsonb) from anon;
grant execute on function public.admin_play_trial_set(jsonb) to authenticated;

-- ---------- 8. Cấu hình mặc định (chỉ đặt khi CHƯA có play_trial, on = false) + mốc play_trial_v = 111 ----------
update public.settings
   set data = (
     case
       when jsonb_typeof(coalesce(data, '{}'::jsonb)->'play_trial') = 'object'
         then coalesce(data, '{}'::jsonb)
       else coalesce(data, '{}'::jsonb) || jsonb_build_object(
         'play_trial',
         '{"on": false, "days": 14, "ram": 5, "cpu": 8, "android": "12", "max_total": 25, "min_topup": 0, "note": "", "note_en": ""}'::jsonb
       )
     end
   ) || '{"play_trial_v": 111}'::jsonb
 where id = 1;

commit;
notify pgrst, 'reload schema';
