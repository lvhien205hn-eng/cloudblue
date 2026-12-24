-- =====================================================================================================
-- CloudBlue v113 (25/12/2026) — 🧪 NGƯỜI THỬ CH PLAY (ĐĂNG KÝ GMAIL, BÁO CÁO, TIẾN ĐỘ)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   Cho phép người dùng đăng ký Gmail tham gia đợt thử nghiệm kín trên CH Play (gói vn.cloudblue.app),
--   xác nhận đã tham gia thử, gửi báo cáo lỗi / góp ý, và theo dõi tiến độ lên CH Play + quà dùng thử.
--   Đồng thời cung cấp RPC quản trị cho admin duyệt danh sách, trả lời báo cáo và cấu hình bật/tắt, sức chứa.
--
-- Nguyên tắc tách biệt:
--   CHỈ THÊM MỚI — không sửa bảng / hàm đang chạy, không trigger.
--
-- Thành phần:
--   1. Bảng public.play_testers — danh sách Gmail đăng ký thử CH Play (mỗi user_id 1 dòng, lower(gmail) duy nhất);
--      bật RLS không policy, thu hồi quyền public / anon / authenticated (cả bảng và sequence),
--      chỉ cấp select, update cho service_role (để máy theo dõi đồng bộ qua REST).
--   2. Bảng public.play_tester_reports — báo cáo lỗi / góp ý từ người thử;
--      bật RLS không policy, thu hồi toàn bộ quyền public / anon / authenticated (cả bảng và sequence).
--   3. Hàm nội bộ (security definer, thu hồi quyền public / anon / authenticated):
--      _play_tester_cfg(), _play_tester_progress(), _play_tester_gift().
--   4. RPC người dùng (security definer):
--      play_tester_me() (anon + authenticated), play_tester_join(text), play_tester_joined(),
--      play_tester_report(text, text) (chỉ authenticated).
--   5. RPC quản trị (security definer, is_admin(), chỉ authenticated):
--      admin_play_tester_list(), admin_play_tester_set(bigint, text),
--      admin_play_tester_report_set(bigint, text, text), admin_play_tester_cfg(jsonb).
--   6. Đặt mặc định settings.data.play_tester = {"on": true, "cap": 100} (chỉ khi chưa là object)
--      và settings.data.play_tester_v = 113.
--
-- Chạy lại nhiều lần an toàn (idempotent).
--
-- Kiểm sau khi chạy:
--   select data->'play_tester_v' v, data->'play_tester' cfg from public.settings where id = 1; -- v = 113
--   select proname, prosecdef from pg_proc where proname in (
--     '_play_tester_cfg','_play_tester_progress','_play_tester_gift',
--     'play_tester_me','play_tester_join','play_tester_joined','play_tester_report',
--     'admin_play_tester_list','admin_play_tester_set','admin_play_tester_report_set','admin_play_tester_cfg');
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v113-kiem-thu.sql)
--
-- Gỡ (nếu cần):
--   update public.settings set data = coalesce(data, '{}'::jsonb) - 'play_tester' - 'play_tester_v' where id = 1;
--   drop function if exists public.admin_play_tester_cfg(jsonb);
--   drop function if exists public.admin_play_tester_report_set(bigint, text, text);
--   drop function if exists public.admin_play_tester_set(bigint, text);
--   drop function if exists public.admin_play_tester_list();
--   drop function if exists public.play_tester_report(text, text);
--   drop function if exists public.play_tester_joined();
--   drop function if exists public.play_tester_join(text);
--   drop function if exists public.play_tester_me();
--   drop function if exists public._play_tester_gift();
--   drop function if exists public._play_tester_progress();
--   drop function if exists public._play_tester_cfg();
--   drop table if exists public.play_tester_reports;
--   drop table if exists public.play_testers;
-- =====================================================================================================

begin;

-- ---------- 1. Bảng danh sách người thử CH Play ----------
create table if not exists public.play_testers (
  id bigserial primary key,
  user_id uuid not null unique,
  gmail text not null,
  status text not null default 'pending' check (status in ('pending', 'added', 'joined', 'removed')),
  sync_note text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  added_at timestamptz,
  joined_at timestamptz
);
create unique index if not exists play_testers_gmail_uq on public.play_testers (lower(gmail));
create index if not exists play_testers_status_idx on public.play_testers (status);
alter table public.play_testers enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_testers from public, anon, authenticated;
revoke all on sequence public.play_testers_id_seq from public, anon, authenticated;
grant select, update on table public.play_testers to service_role;

-- ---------- 2. Bảng báo cáo / góp ý của người thử ----------
create table if not exists public.play_tester_reports (
  id bigserial primary key,
  user_id uuid not null,
  kind text not null check (kind in ('bug', 'idea', 'other')),
  body text not null,
  status text not null default 'new' check (status in ('new', 'seen', 'done')),
  reply text not null default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists play_tester_reports_user_idx on public.play_tester_reports (user_id, created_at desc);
alter table public.play_tester_reports enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_tester_reports from public, anon, authenticated;
revoke all on sequence public.play_tester_reports_id_seq from public, anon, authenticated;

-- ---------- 3. Hàm nội bộ đọc cấu hình settings.data.play_tester ----------
create or replace function public._play_tester_cfg()
returns jsonb
language sql
stable
security definer
set search_path = public
as $function$
  select coalesce(
    (select case when jsonb_typeof(s.data->'play_tester') = 'object' then s.data->'play_tester' end
       from public.settings s where s.id = 1),
    '{}'::jsonb
  )
$function$;
revoke all on function public._play_tester_cfg() from public;
revoke all on function public._play_tester_cfg() from anon, authenticated;

-- ---------- 4. Hàm nội bộ tổng hợp tiến độ lên CH Play ----------
create or replace function public._play_tester_progress()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  d jsonb := null;
  v_opted int := 0;
  v_need int := 12;
  v_days_n int := 0;
  v_days_need int := 14;
  v_since text := null;
  v_days_done boolean := false;
  v_prod_state text := '';
  v_store_live boolean := false;
  v_checked_at text := null;
  v_err text := '';
  v_stage text := 'need_testers';
  v_signups int := 0;
  v_added int := 0;
  v_joined int := 0;
  s text;
  n int;
begin
  if to_regclass('public.play_track') is not null then
    execute 'select data from public.play_track where id = 1' into d;
  end if;

  if d is not null and jsonb_typeof(d) = 'object' then
    s := coalesce(d->'testers'->>'opted', '');
    if s ~ '^[0-9]{1,6}$' then
      v_opted := s::int;
    end if;

    s := coalesce(d->'testers'->>'need', '');
    if s ~ '^[0-9]{1,4}$' then
      n := s::int;
      if n between 1 and 1000 then
        v_need := n;
      end if;
    end if;

    s := coalesce(d->'days'->>'n', '');
    if s ~ '^[0-9]{1,4}$' then
      v_days_n := s::int;
    end if;

    s := coalesce(d->'days'->>'need', '');
    if s ~ '^[0-9]{1,3}$' then
      n := s::int;
      if n between 1 and 365 then
        v_days_need := n;
      end if;
    end if;

    s := coalesce(d->'days'->>'since', '');
    if s ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}' then
      v_since := left(s, 10);
    end if;

    v_days_done := coalesce(d->'days'->>'done', '') = 'true';

    s := coalesce(d->'prod_access'->>'state', '');
    if s in ('locked', 'can_apply', 'applied', 'granted', 'rejected') then
      v_prod_state := s;
    end if;

    v_store_live := coalesce(d->'store'->>'live', '') = 'true';
    v_checked_at := nullif(left(coalesce(d->>'checked_at', ''), 40), '');
    v_err := left(coalesce(d->>'err', ''), 20);
  end if;

  v_stage := case
    when v_store_live then 'live'
    when v_prod_state in ('applied', 'granted') then 'prod_review'
    when v_prod_state = 'can_apply' or (v_opted >= v_need and v_days_done) then 'can_apply'
    when v_opted >= v_need then 'counting'
    else 'need_testers'
  end;

  select
    count(*) filter (where status <> 'removed')::int,
    count(*) filter (where status in ('added', 'joined'))::int,
    count(*) filter (where status = 'joined')::int
    into v_signups, v_added, v_joined
    from public.play_testers;

  return jsonb_build_object(
    'opted', v_opted,
    'need', v_need,
    'days_n', v_days_n,
    'days_need', v_days_need,
    'since', v_since,
    'stage', v_stage,
    'prod_state', v_prod_state,
    'store_live', v_store_live,
    'checked_at', v_checked_at,
    'err', v_err,
    'signups', coalesce(v_signups, 0),
    'added', coalesce(v_added, 0),
    'joined', coalesce(v_joined, 0)
  );
end $function$;
revoke all on function public._play_tester_progress() from public;
revoke all on function public._play_tester_progress() from anon, authenticated;

-- ---------- 5. Hàm nội bộ đọc thông tin quà dùng thử CH Play (v111) ----------
create or replace function public._play_tester_gift()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  g jsonb;
begin
  if to_regprocedure('public.play_trial_status()') is null then
    return '{"on":false,"ram":0,"cpu":0,"days":0,"left":0}'::jsonb;
  end if;

  execute 'select public.play_trial_status()' into g;

  return jsonb_build_object(
    'on', coalesce((g->>'on')::boolean, false),
    'ram', g->'ram',
    'cpu', g->'cpu',
    'days', g->'days',
    'left', g->'left'
  );
end $function$;
revoke all on function public._play_tester_gift() from public;
revoke all on function public._play_tester_gift() from anon, authenticated;

-- ---------- 6. RPC xem tiến độ + thông tin đăng ký / báo cáo của chính mình ----------
create or replace function public.play_tester_me()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 100;
  v_prog jsonb;
  v_full boolean := false;
  v_uid uuid := auth.uid();
  v_row public.play_testers;
  v_has_trial boolean := false;
  v_me jsonb := null;
  v_reports jsonb := '[]'::jsonb;
  n int;
begin
  cfg := public._play_tester_cfg();
  v_on := coalesce(cfg->>'on', 'true') <> 'false';
  if coalesce(cfg->>'cap', '') ~ '^[0-9]{1,4}$' then
    n := (cfg->>'cap')::int;
    if n between 1 and 2000 then
      v_cap := n;
    end if;
  end if;

  v_prog := public._play_tester_progress();
  v_full := coalesce((v_prog->>'signups')::int, 0) >= v_cap;

  if v_uid is not null then
    select * into v_row
      from public.play_testers
     where user_id = v_uid;

    if found then
      if to_regclass('public.play_trials') is not null then
        execute 'select exists(select 1 from public.play_trials where user_id = $1)'
          into v_has_trial using v_uid;
      end if;

      v_me := jsonb_build_object(
        'gmail', v_row.gmail,
        'status', v_row.status,
        'sync_note', v_row.sync_note,
        'created_at', v_row.created_at,
        'added_at', v_row.added_at,
        'joined_at', v_row.joined_at,
        'has_trial', coalesce(v_has_trial, false)
      );
    end if;

    select coalesce(jsonb_agg(
      jsonb_build_object(
        'id', x.id,
        'kind', x.kind,
        'body', x.body,
        'status', x.status,
        'reply', x.reply,
        'created_at', x.created_at,
        'updated_at', x.updated_at
      )
      order by x.created_at desc, x.id desc
    ), '[]'::jsonb)
    into v_reports
    from (
      select rp.id, rp.kind, rp.body, rp.status, rp.reply, rp.created_at, rp.updated_at
        from public.play_tester_reports rp
       where rp.user_id = auth.uid()
       order by rp.created_at desc, rp.id desc
       limit 20
    ) x;
  end if;

  return jsonb_build_object(
    'v', 113,
    'on', v_on,
    'cap', v_cap,
    'full', v_full,
    'progress', v_prog,
    'gift', public._play_tester_gift(),
    'links', jsonb_build_object(
      'join', 'https://play.google.com/apps/testing/vn.cloudblue.app',
      'store', 'https://play.google.com/store/apps/details?id=vn.cloudblue.app',
      'web', 'https://cloudblue.vn/#thu-chplay'
    ),
    'me', v_me,
    'reports', v_reports
  );
end $function$;
revoke all on function public.play_tester_me() from public;
grant execute on function public.play_tester_me() to anon, authenticated;

-- ---------- 7. RPC đăng ký / đổi Gmail thử nghiệm CH Play ----------
create or replace function public.play_tester_join(p_gmail text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
declare
  v_uid uuid := auth.uid();
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 100;
  g text;
  v_row public.play_testers;
  v_cnt int := 0;
  n int;
begin
  if v_uid is null then
    raise exception 'AUTH';
  end if;

  perform pg_advisory_xact_lock(hashtext('cb_play_tester_join'));

  cfg := public._play_tester_cfg();
  v_on := coalesce(cfg->>'on', 'true') <> 'false';
  if not v_on then
    raise exception 'PT_OFF';
  end if;

  if coalesce(cfg->>'cap', '') ~ '^[0-9]{1,4}$' then
    n := (cfg->>'cap')::int;
    if n between 1 and 2000 then
      v_cap := n;
    end if;
  end if;

  g := lower(trim(coalesce(p_gmail, '')));
  if char_length(g) < 6 or char_length(g) > 120 or g !~ '^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$' then
    raise exception 'PT_BAD_EMAIL';
  end if;

  if exists(select 1 from public.play_testers where lower(gmail) = g and user_id <> v_uid) then
    raise exception 'PT_EMAIL_TAKEN';
  end if;

  select * into v_row
    from public.play_testers
   where user_id = v_uid;

  if found then
    -- Gmail shop đã « Bỏ » thì không tự gửi lại đúng Gmail đó (phải gửi Gmail khác)
    if lower(v_row.gmail) = g and v_row.status = 'removed' then
      raise exception 'PT_REMOVED';
    end if;
    if lower(v_row.gmail) = g then
      return public.play_tester_me();
    end if;

    if v_row.updated_at > now() - interval '30 seconds' and v_row.status <> 'removed' then
      raise exception 'PT_SLOW';
    end if;

    -- Dòng đang « Bỏ » quay lại hàng chờ thì cũng tính vào số suất
    if v_row.status = 'removed' then
      select count(*)::int into v_cnt
        from public.play_testers
       where status <> 'removed';
      if v_cnt >= v_cap then
        raise exception 'PT_FULL';
      end if;
    end if;

    update public.play_testers
       set gmail = g,
           status = 'pending',
           sync_note = '',
           added_at = null,
           joined_at = null,
           updated_at = now()
     where user_id = v_uid;
  else
    select count(*)::int into v_cnt
      from public.play_testers
     where status <> 'removed';

    if v_cnt >= v_cap then
      raise exception 'PT_FULL';
    end if;

    insert into public.play_testers(user_id, gmail)
    values (v_uid, g);
  end if;

  return public.play_tester_me();
end $function$;
revoke all on function public.play_tester_join(text) from public;
revoke all on function public.play_tester_join(text) from anon;
grant execute on function public.play_tester_join(text) to authenticated;

-- ---------- 8. RPC xác nhận người dùng đã bấm tham gia trên CH Play ----------
create or replace function public.play_tester_joined()
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
declare
  v_uid uuid := auth.uid();
  v_row public.play_testers;
begin
  if v_uid is null then
    raise exception 'AUTH';
  end if;

  select * into v_row
    from public.play_testers
   where user_id = v_uid;

  if not found then
    raise exception 'PT_NONE';
  end if;
  if v_row.status = 'pending' then
    raise exception 'PT_NOT_ADDED';
  end if;
  if v_row.status = 'removed' then
    raise exception 'PT_REMOVED';
  end if;

  if v_row.status = 'added' then
    update public.play_testers
       set status = 'joined',
           joined_at = now(),
           updated_at = now()
     where user_id = v_uid;
  end if;

  return public.play_tester_me();
end $function$;
revoke all on function public.play_tester_joined() from public;
revoke all on function public.play_tester_joined() from anon;
grant execute on function public.play_tester_joined() to authenticated;

-- ---------- 9. RPC gửi báo cáo lỗi / góp ý của người thử ----------
create or replace function public.play_tester_report(p_kind text, p_body text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
declare
  v_uid uuid := auth.uid();
  v_kind text;
  b text;
  v_cnt int := 0;
begin
  if v_uid is null then
    raise exception 'AUTH';
  end if;

  if not exists(select 1 from public.play_testers where user_id = v_uid) then
    raise exception 'PT_NONE';
  end if;

  v_kind := trim(coalesce(p_kind, ''));
  if v_kind not in ('bug', 'idea', 'other') then
    raise exception 'PT_BAD';
  end if;

  b := trim(coalesce(p_body, ''));
  if char_length(b) < 3 or char_length(b) > 1000 then
    raise exception 'PT_BAD';
  end if;

  select count(*)::int into v_cnt
    from public.play_tester_reports
   where user_id = v_uid
     and created_at > now() - interval '24 hours';

  if v_cnt >= 10 then
    raise exception 'PT_SLOW';
  end if;

  insert into public.play_tester_reports(user_id, kind, body)
  values (v_uid, v_kind, b);

  return public.play_tester_me();
end $function$;
revoke all on function public.play_tester_report(text, text) from public;
revoke all on function public.play_tester_report(text, text) from anon;
grant execute on function public.play_tester_report(text, text) to authenticated;

-- ---------- 10. RPC admin xem toàn bộ danh sách người thử + báo cáo ----------
create or replace function public.admin_play_tester_list()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
declare
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 100;
  v_c_pending int := 0;
  v_c_added int := 0;
  v_c_joined int := 0;
  v_c_removed int := 0;
  v_c_reports_new int := 0;
  v_rows jsonb := '[]'::jsonb;
  v_reports jsonb := '[]'::jsonb;
  n int;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  cfg := public._play_tester_cfg();
  v_on := coalesce(cfg->>'on', 'true') <> 'false';
  if coalesce(cfg->>'cap', '') ~ '^[0-9]{1,4}$' then
    n := (cfg->>'cap')::int;
    if n between 1 and 2000 then
      v_cap := n;
    end if;
  end if;

  select
    count(*) filter (where status = 'pending')::int,
    count(*) filter (where status = 'added')::int,
    count(*) filter (where status = 'joined')::int,
    count(*) filter (where status = 'removed')::int
    into v_c_pending, v_c_added, v_c_joined, v_c_removed
    from public.play_testers;

  select count(*)::int into v_c_reports_new
    from public.play_tester_reports
   where status = 'new';

  if to_regclass('public.play_trials') is not null then
    select coalesce(jsonb_agg(
      jsonb_build_object(
        'id', x.id,
        'username', x.username,
        'gmail', x.gmail,
        'status', x.status,
        'sync_note', x.sync_note,
        'created_at', x.created_at,
        'added_at', x.added_at,
        'joined_at', x.joined_at,
        'has_trial', x.has_trial,
        'reports_n', x.reports_n
      )
      order by x.created_at desc, x.id desc
    ), '[]'::jsonb)
    into v_rows
    from (
      select
        t.id,
        pf.username,
        t.gmail,
        t.status,
        t.sync_note,
        t.created_at,
        t.added_at,
        t.joined_at,
        exists(select 1 from public.play_trials pt where pt.user_id = t.user_id) as has_trial,
        (select count(*)::int from public.play_tester_reports rp where rp.user_id = t.user_id) as reports_n
      from public.play_testers t
      left join public.profiles pf on pf.id = t.user_id
      order by t.created_at desc, t.id desc
      limit 500
    ) x;
  else
    select coalesce(jsonb_agg(
      jsonb_build_object(
        'id', x.id,
        'username', x.username,
        'gmail', x.gmail,
        'status', x.status,
        'sync_note', x.sync_note,
        'created_at', x.created_at,
        'added_at', x.added_at,
        'joined_at', x.joined_at,
        'has_trial', false,
        'reports_n', x.reports_n
      )
      order by x.created_at desc, x.id desc
    ), '[]'::jsonb)
    into v_rows
    from (
      select
        t.id,
        pf.username,
        t.gmail,
        t.status,
        t.sync_note,
        t.created_at,
        t.added_at,
        t.joined_at,
        (select count(*)::int from public.play_tester_reports rp where rp.user_id = t.user_id) as reports_n
      from public.play_testers t
      left join public.profiles pf on pf.id = t.user_id
      order by t.created_at desc, t.id desc
      limit 500
    ) x;
  end if;

  select coalesce(jsonb_agg(
    jsonb_build_object(
      'id', x.id,
      'username', x.username,
      'gmail', x.gmail,
      'kind', x.kind,
      'body', x.body,
      'status', x.status,
      'reply', x.reply,
      'created_at', x.created_at,
      'updated_at', x.updated_at
    )
    order by x.created_at desc, x.id desc
  ), '[]'::jsonb)
  into v_reports
  from (
    select
      rp.id,
      pf.username,
      t.gmail,
      rp.kind,
      rp.body,
      rp.status,
      rp.reply,
      rp.created_at,
      rp.updated_at
    from public.play_tester_reports rp
    left join public.profiles pf on pf.id = rp.user_id
    left join public.play_testers t on t.user_id = rp.user_id
    order by rp.created_at desc, rp.id desc
    limit 300
  ) x;

  return jsonb_build_object(
    'v', 113,
    'cfg', jsonb_build_object('on', v_on, 'cap', v_cap),
    'progress', public._play_tester_progress(),
    'gift', public._play_tester_gift(),
    'links', jsonb_build_object(
      'join', 'https://play.google.com/apps/testing/vn.cloudblue.app',
      'store', 'https://play.google.com/store/apps/details?id=vn.cloudblue.app',
      'web', 'https://cloudblue.vn/#thu-chplay'
    ),
    'counts', jsonb_build_object(
      'pending', coalesce(v_c_pending, 0),
      'added', coalesce(v_c_added, 0),
      'joined', coalesce(v_c_joined, 0),
      'removed', coalesce(v_c_removed, 0),
      'reports_new', coalesce(v_c_reports_new, 0)
    ),
    'rows', v_rows,
    'reports', v_reports
  );
end $function$;
revoke all on function public.admin_play_tester_list() from public;
revoke all on function public.admin_play_tester_list() from anon;
grant execute on function public.admin_play_tester_list() to authenticated;

-- ---------- 11. RPC admin đổi trạng thái 1 người thử ----------
create or replace function public.admin_play_tester_set(p_id bigint, p_status text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_id is null or coalesce(p_status, '') not in ('pending', 'added', 'joined', 'removed') then
    raise exception 'PT_BAD';
  end if;

  update public.play_testers
     set status = p_status,
         updated_at = now(),
         added_at = case
           when p_status in ('added', 'joined') then coalesce(added_at, now())
           when p_status = 'pending' then null
           else added_at
         end,
         joined_at = case
           when p_status = 'joined' then coalesce(joined_at, now())
           when p_status in ('pending', 'added') then null
           else joined_at
         end,
         sync_note = case
           when p_status = 'pending' then ''
           else sync_note
         end
   where id = p_id;

  if not found then
    raise exception 'PT_NONE';
  end if;

  return public.admin_play_tester_list();
end $function$;
revoke all on function public.admin_play_tester_set(bigint, text) from public;
revoke all on function public.admin_play_tester_set(bigint, text) from anon;
grant execute on function public.admin_play_tester_set(bigint, text) to authenticated;

-- ---------- 12. RPC admin xử lý và phản hồi báo cáo ----------
create or replace function public.admin_play_tester_report_set(p_id bigint, p_status text, p_reply text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_id is null or coalesce(p_status, '') not in ('new', 'seen', 'done') then
    raise exception 'PT_BAD';
  end if;

  update public.play_tester_reports
     set status = p_status,
         reply = left(trim(coalesce(p_reply, '')), 1000),
         updated_at = now()
   where id = p_id;

  if not found then
    raise exception 'PT_NONE';
  end if;

  return public.admin_play_tester_list();
end $function$;
revoke all on function public.admin_play_tester_report_set(bigint, text, text) from public;
revoke all on function public.admin_play_tester_report_set(bigint, text, text) from anon;
grant execute on function public.admin_play_tester_report_set(bigint, text, text) to authenticated;

-- ---------- 13. RPC admin cập nhật cấu hình settings.data.play_tester ----------
create or replace function public.admin_play_tester_cfg(p_cfg jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
declare
  t jsonb;
  v_on boolean := true;
  v_cap int := 100;
  v_new jsonb;
  n int;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_cfg is null or jsonb_typeof(p_cfg) <> 'object' then
    raise exception 'PT_BAD';
  end if;

  t := public._play_tester_cfg();
  v_on := coalesce(t->>'on', 'true') <> 'false';
  if coalesce(t->>'cap', '') ~ '^[0-9]{1,4}$' then
    n := (t->>'cap')::int;
    if n between 1 and 2000 then
      v_cap := n;
    end if;
  end if;

  if p_cfg ? 'on' then
    if jsonb_typeof(p_cfg->'on') <> 'boolean' then
      raise exception 'PT_BAD';
    end if;
    v_on := (p_cfg->>'on')::boolean;
  end if;

  if p_cfg ? 'cap' then
    if jsonb_typeof(p_cfg->'cap') <> 'number' or coalesce(p_cfg->>'cap', '') !~ '^[0-9]{1,4}$' then
      raise exception 'PT_BAD';
    end if;
    n := (p_cfg->>'cap')::int;
    if n < 1 or n > 2000 then
      raise exception 'PT_BAD';
    end if;
    v_cap := n;
  end if;

  v_new := jsonb_build_object('on', v_on, 'cap', v_cap);

  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_tester}', v_new, true)
   where id = 1;

  return v_new;
end $function$;
revoke all on function public.admin_play_tester_cfg(jsonb) from public;
revoke all on function public.admin_play_tester_cfg(jsonb) from anon;
grant execute on function public.admin_play_tester_cfg(jsonb) to authenticated;

-- ---------- 14. Cấu hình mặc định (chỉ đặt khi CHƯA là object) + mốc play_tester_v = 113 ----------
update public.settings
   set data = (
     case
       when jsonb_typeof(coalesce(data, '{}'::jsonb)->'play_tester') = 'object'
         then coalesce(data, '{}'::jsonb)
       else coalesce(data, '{}'::jsonb) || jsonb_build_object(
         'play_tester',
         '{"on": true, "cap": 100}'::jsonb
       )
     end
   ) || '{"play_tester_v": 113}'::jsonb
 where id = 1;

commit;
notify pgrst, 'reload schema';
