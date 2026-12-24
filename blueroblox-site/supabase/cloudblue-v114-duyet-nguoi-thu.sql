-- =====================================================================================================
-- CloudBlue v114 (25/12/2026) — 🧪 DUYỆT NGƯỜI THỬ CH PLAY (#48) + MÁY THEO DÕI ĐA MÁY (#49)
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   1. (#48) Bổ sung bước « Chờ shop duyệt » (status = 'review') và ngưỡng nạp tối thiểu (min_topup,
--      mặc định 100.000đ) trước khi người dùng đăng ký Gmail thử nghiệm CH Play.
--      - Khi approve = true: người đăng ký mới hoặc đổi Gmail vào trạng thái 'review'; admin duyệt
--        hàng loạt (admin_play_tester_approve) để chuyển sang 'pending' cho máy theo dõi thêm lên Play.
--      - Khi admin tắt duyệt (approve = false): mọi dòng đang 'review' tự động đẩy sang 'pending'.
--   2. (#49) Thêm 2 bảng nội bộ play_track_hosts & play_track_notes cùng 2 hàm service_role
--      (play_track_note_once, play_track_runner_set) để nhiều máy theo dõi báo nhịp tim, khử trùng lặp
--      thông báo và luân phiên máy chạy an toàn (CAS theo p_expect).
--
-- Cách chạy:
--   Chạy toàn bộ tệp này trong Supabase SQL Editor (sau khi đã chạy v113).
--   Chạy lại nhiều lần an toàn (idempotent).
--
-- Chuyển dữ liệu hiện có:
--   Cuối tệp sẽ chuyển các dòng đang 'pending' sang 'review' CHỈ KHI settings.data.play_tester.approve
--   đang là true (mặc định). Nếu shop đã tắt duyệt (approve = false) thì chạy lại sẽ KHÔNG đảo ngược.
--
-- Kiểm sau khi chạy:
--   select data->'play_tester_v' v, data->'play_tester' cfg from public.settings where id = 1; -- v = 114
--   (và chạy tệp kiểm thử giao dịch blueroblox-site/supabase/cloudblue-v114-kiem-thu.sql)
-- =====================================================================================================

begin;

-- ---------- 1. Mở rộng ràng buộc trạng thái play_testers thêm 'review' ----------
alter table public.play_testers drop constraint if exists play_testers_status_check;
alter table public.play_testers add constraint play_testers_status_check
  check (status in ('review', 'pending', 'added', 'joined', 'removed'));

-- ---------- 2. Bảng nội bộ cho máy theo dõi đa máy (#49) ----------
create table if not exists public.play_track_hosts (
  host text primary key check (host ~ '^[a-z0-9-]{1,32}$'),
  label text check (char_length(label) <= 60),
  at timestamptz not null default now(),
  ready boolean not null default false,
  note text check (char_length(note) <= 200),
  ver text check (char_length(ver) <= 20)
);
alter table public.play_track_hosts enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_track_hosts from public, anon, authenticated;
grant all on table public.play_track_hosts to service_role;

create table if not exists public.play_track_notes (
  k text primary key check (char_length(k) between 1 and 120),
  at timestamptz not null default now()
);
alter table public.play_track_notes enable row level security; -- KHÔNG tạo policy nào
revoke all on table public.play_track_notes from public, anon, authenticated;
grant all on table public.play_track_notes to service_role;

-- ---------- 3. Hàm nội bộ tính tổng nạp thành công của 1 người dùng ----------
create or replace function public._play_tester_topup(p_uid uuid)
returns bigint
language sql
stable
security definer
set search_path to 'public'
as $function$
  select coalesce(sum(t.amount), 0)::bigint
    from public.topups t
   where t.user_id = p_uid
     and t.status = 'done';
$function$;
revoke all on function public._play_tester_topup(uuid) from public;
revoke all on function public._play_tester_topup(uuid) from anon, authenticated;

-- ---------- 4. Hàm nội bộ đọc và chuẩn hoá cấu hình settings.data.play_tester ----------
create or replace function public._play_tester_cfg()
returns jsonb
language plpgsql
stable
security definer
set search_path to 'public'
as $function$
declare
  raw jsonb;
  v_on boolean := true;
  v_cap int := 2000;
  v_approve boolean := true;
  v_min_topup int := 100000;
  v_runner text := null;
  v_next_runner text := null;
  v_handover_after int := 3;
  s text;
  n int;
begin
  select case when jsonb_typeof(s0.data->'play_tester') = 'object' then s0.data->'play_tester' end
    into raw
    from public.settings s0
   where s0.id = 1;

  raw := coalesce(raw, '{}'::jsonb);

  if jsonb_typeof(raw->'on') = 'boolean' then
    v_on := (raw->>'on')::boolean;
  elsif coalesce(raw->>'on', 'true') = 'false' then
    v_on := false;
  end if;

  s := coalesce(raw->>'cap', '');
  if s ~ '^[0-9]{1,4}$' then
    n := s::int;
    if n between 1 and 2000 then
      v_cap := n;
    end if;
  end if;

  if jsonb_typeof(raw->'approve') = 'boolean' then
    v_approve := (raw->>'approve')::boolean;
  elsif coalesce(raw->>'approve', 'true') = 'false' then
    v_approve := false;
  end if;

  s := coalesce(raw->>'min_topup', '');
  if jsonb_typeof(raw->'min_topup') = 'number' and s ~ '^[0-9]{1,8}$' then
    n := s::int;
    if n between 0 and 10000000 then
      v_min_topup := n;
    end if;
  end if;

  if jsonb_typeof(raw->'runner') = 'string' then
    s := btrim(raw->>'runner');
    if s ~ '^[a-z0-9-]{1,32}$' then
      v_runner := s;
    end if;
  end if;

  if jsonb_typeof(raw->'next_runner') = 'string' then
    s := btrim(raw->>'next_runner');
    if s ~ '^[a-z0-9-]{1,32}$' then
      v_next_runner := s;
    end if;
  end if;

  s := coalesce(raw->>'handover_after', '');
  if jsonb_typeof(raw->'handover_after') = 'number' and s ~ '^[0-9]{1,2}$' then
    n := s::int;
    if n between 0 and 50 then
      v_handover_after := n;
    end if;
  end if;

  return raw || jsonb_build_object(
    'on', v_on,
    'cap', v_cap,
    'approve', v_approve,
    'min_topup', v_min_topup,
    'runner', v_runner,
    'next_runner', v_next_runner,
    'handover_after', v_handover_after
  );
end $function$;
revoke all on function public._play_tester_cfg() from public;
revoke all on function public._play_tester_cfg() from anon, authenticated;

-- ---------- 4b. Chuyển dòng 'pending' hiện có sang 'review' CHỈ LẦN ĐẦU nâng lên v114 (play_tester_v < 114) và approve = true ----------
--      (chạy lại tệp này sau khi shop đã duyệt thì KHÔNG đẩy Gmail đã duyệt về « chờ duyệt » nữa)
update public.play_testers
   set status = 'review',
       updated_at = now()
 where status = 'pending'
   and coalesce((select case when coalesce(data->>'play_tester_v', '') ~ '^[0-9]{1,6}$' then (data->>'play_tester_v')::int end
                    from public.settings where id = 1), 0) < 114
   and coalesce((select (data->'play_tester'->>'approve')::boolean from public.settings where id = 1), true);

-- ---------- 5. Cập nhật settings mặc định (không ghi đè khoá đã có) + mốc play_tester_v = 114 ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object(
     'play_tester',
     jsonb_build_object(
       'on', true,
       'cap', 2000,
       'approve', true,
       'min_topup', 100000,
       'runner', null,
       'next_runner', null,
       'handover_after', 3
     ) || case
       when jsonb_typeof(coalesce(data, '{}'::jsonb)->'play_tester') = 'object'
         then coalesce(data, '{}'::jsonb)->'play_tester'
       else '{}'::jsonb
     end,
     'play_tester_v', 114
   )
 where id = 1;

-- ---------- 6. RPC xem tiến độ + thông tin đăng ký / báo cáo của chính mình ----------
create or replace function public.play_tester_me()
returns jsonb
language plpgsql
stable
security definer
set search_path to 'public'
as $function$
declare
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 2000;
  v_approve boolean := true;
  v_min_topup int := 100000;
  v_prog jsonb;
  v_full boolean := false;
  v_uid uuid := auth.uid();
  v_my_topup bigint := null;
  v_row public.play_testers;
  v_has_trial boolean := false;
  v_me jsonb := null;
  v_reports jsonb := '[]'::jsonb;
begin
  cfg := public._play_tester_cfg();
  v_on := coalesce((cfg->>'on')::boolean, true);
  v_cap := coalesce((cfg->>'cap')::int, 2000);
  v_approve := coalesce((cfg->>'approve')::boolean, true);
  v_min_topup := coalesce((cfg->>'min_topup')::int, 100000);

  v_prog := public._play_tester_progress();
  v_full := coalesce((v_prog->>'signups')::int, 0) >= v_cap;

  if v_uid is not null then
    v_my_topup := public._play_tester_topup(v_uid);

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
    'v', 114,
    'on', v_on,
    'cap', v_cap,
    'full', v_full,
    'approve', v_approve,
    'min_topup', v_min_topup,
    'my_topup', v_my_topup,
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

-- ---------- 7. RPC đăng ký / đổi Gmail thử nghiệm CH Play (thêm kiểm mức nạp + trạng thái review) ----------
create or replace function public.play_tester_join(p_gmail text)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  v_uid uuid := auth.uid();
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 2000;
  v_approve boolean := true;
  v_min_topup int := 100000;
  v_next_status text := 'review';
  g text;
  v_row public.play_testers;
  v_cnt int := 0;
begin
  if v_uid is null then
    raise exception 'AUTH';
  end if;

  perform pg_advisory_xact_lock(hashtext('cb_play_tester_join'));

  cfg := public._play_tester_cfg();
  v_on := coalesce((cfg->>'on')::boolean, true);
  if not v_on then
    raise exception 'PT_OFF';
  end if;

  v_cap := coalesce((cfg->>'cap')::int, 2000);
  v_approve := coalesce((cfg->>'approve')::boolean, true);
  v_min_topup := coalesce((cfg->>'min_topup')::int, 100000);
  v_next_status := case when v_approve then 'review' else 'pending' end;

  g := lower(trim(coalesce(p_gmail, '')));
  if char_length(g) < 6 or char_length(g) > 120 or g !~ '^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$' then
    raise exception 'PT_BAD_EMAIL';
  end if;

  if v_min_topup > 0 and public._play_tester_topup(v_uid) < v_min_topup then
    raise exception 'PT_LOW_TOPUP';
  end if;

  if exists(select 1 from public.play_testers where lower(gmail) = g and user_id <> v_uid) then
    raise exception 'PT_EMAIL_TAKEN';
  end if;

  select * into v_row
    from public.play_testers
   where user_id = v_uid;

  if found then
    if lower(v_row.gmail) = g and v_row.status = 'removed' then
      raise exception 'PT_REMOVED';
    end if;
    if lower(v_row.gmail) = g then
      return public.play_tester_me();
    end if;

    if v_row.updated_at > now() - interval '30 seconds' and v_row.status <> 'removed' then
      raise exception 'PT_SLOW';
    end if;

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
           status = v_next_status,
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

    insert into public.play_testers(user_id, gmail, status)
    values (v_uid, g, v_next_status);
  end if;

  return public.play_tester_me();
end $function$;
revoke all on function public.play_tester_join(text) from public;
revoke all on function public.play_tester_join(text) from anon;
grant execute on function public.play_tester_join(text) to authenticated;

-- ---------- 8. RPC admin xem toàn bộ danh sách người thử + báo cáo + máy theo dõi ----------
create or replace function public.admin_play_tester_list()
returns jsonb
language plpgsql
stable
security definer
set search_path to 'public'
as $function$
declare
  cfg jsonb;
  v_on boolean := true;
  v_cap int := 2000;
  v_approve boolean := true;
  v_min_topup int := 100000;
  v_runner text := null;
  v_next_runner text := null;
  v_handover_after int := 3;
  v_c_review int := 0;
  v_c_pending int := 0;
  v_c_added int := 0;
  v_c_joined int := 0;
  v_c_removed int := 0;
  v_c_reports_new int := 0;
  v_added_n int := 0;
  v_rows jsonb := '[]'::jsonb;
  v_reports jsonb := '[]'::jsonb;
  v_hosts jsonb := '[]'::jsonb;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  cfg := public._play_tester_cfg();
  v_on := coalesce((cfg->>'on')::boolean, true);
  v_cap := coalesce((cfg->>'cap')::int, 2000);
  v_approve := coalesce((cfg->>'approve')::boolean, true);
  v_min_topup := coalesce((cfg->>'min_topup')::int, 100000);
  v_runner := nullif(btrim(coalesce(cfg->>'runner', '')), '');
  v_next_runner := nullif(btrim(coalesce(cfg->>'next_runner', '')), '');
  v_handover_after := coalesce((cfg->>'handover_after')::int, 3);

  select
    count(*) filter (where status = 'review')::int,
    count(*) filter (where status = 'pending')::int,
    count(*) filter (where status = 'added')::int,
    count(*) filter (where status = 'joined')::int,
    count(*) filter (where status = 'removed')::int
    into v_c_review, v_c_pending, v_c_added, v_c_joined, v_c_removed
    from public.play_testers;

  v_added_n := coalesce(v_c_added, 0) + coalesce(v_c_joined, 0);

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
        'reports_n', x.reports_n,
        'topup', x.topup
      )
      order by case when x.status = 'review' then 0 else 1 end, x.created_at desc, x.id desc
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
        (select count(*)::int from public.play_tester_reports rp where rp.user_id = t.user_id) as reports_n,
        public._play_tester_topup(t.user_id) as topup
      from public.play_testers t
      left join public.profiles pf on pf.id = t.user_id
      order by case when t.status = 'review' then 0 else 1 end, t.created_at desc, t.id desc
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
        'reports_n', x.reports_n,
        'topup', x.topup
      )
      order by case when x.status = 'review' then 0 else 1 end, x.created_at desc, x.id desc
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
        (select count(*)::int from public.play_tester_reports rp where rp.user_id = t.user_id) as reports_n,
        public._play_tester_topup(t.user_id) as topup
      from public.play_testers t
      left join public.profiles pf on pf.id = t.user_id
      order by case when t.status = 'review' then 0 else 1 end, t.created_at desc, t.id desc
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

  select coalesce(jsonb_agg(
    jsonb_build_object(
      'host', h.host,
      'label', h.label,
      'at', h.at,
      'ready', h.ready,
      'note', h.note,
      'ver', h.ver
    )
    order by h.host
  ), '[]'::jsonb)
  into v_hosts
  from public.play_track_hosts h;

  return jsonb_build_object(
    'v', 114,
    'cfg', jsonb_build_object(
      'on', v_on,
      'cap', v_cap,
      'approve', v_approve,
      'min_topup', v_min_topup,
      'runner', v_runner,
      'next_runner', v_next_runner,
      'handover_after', v_handover_after
    ),
    'progress', public._play_tester_progress(),
    'gift', public._play_tester_gift(),
    'links', jsonb_build_object(
      'join', 'https://play.google.com/apps/testing/vn.cloudblue.app',
      'store', 'https://play.google.com/store/apps/details?id=vn.cloudblue.app',
      'web', 'https://cloudblue.vn/#thu-chplay'
    ),
    'counts', jsonb_build_object(
      'review', coalesce(v_c_review, 0),
      'pending', coalesce(v_c_pending, 0),
      'added', coalesce(v_c_added, 0),
      'joined', coalesce(v_c_joined, 0),
      'removed', coalesce(v_c_removed, 0),
      'reports_new', coalesce(v_c_reports_new, 0)
    ),
    'added_n', v_added_n,
    'hosts', v_hosts,
    'rows', v_rows,
    'reports', v_reports
  );
end $function$;
revoke all on function public.admin_play_tester_list() from public;
revoke all on function public.admin_play_tester_list() from anon;
grant execute on function public.admin_play_tester_list() to authenticated;

-- ---------- 9. RPC admin duyệt hàng loạt dòng đang 'review' sang 'pending' ----------
create or replace function public.admin_play_tester_approve(p_ids bigint[])
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  v_n int := 0;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_ids is null or coalesce(array_length(p_ids, 1), 0) = 0 or array_length(p_ids, 1) > 500 then
    raise exception 'PT_BAD';
  end if;

  update public.play_testers
     set status = 'pending',
         sync_note = '',
         added_at = null,
         joined_at = null,
         updated_at = now()
   where id = any(p_ids)
     and status = 'review';

  get diagnostics v_n = row_count;
  return jsonb_build_object('approved', v_n);
end $function$;
revoke all on function public.admin_play_tester_approve(bigint[]) from public;
revoke all on function public.admin_play_tester_approve(bigint[]) from anon;
grant execute on function public.admin_play_tester_approve(bigint[]) to authenticated;

-- ---------- 10. RPC admin đổi trạng thái 1 người thử (hỗ trợ thêm 'review') ----------
create or replace function public.admin_play_tester_set(p_id bigint, p_status text)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_id is null or coalesce(p_status, '') not in ('review', 'pending', 'added', 'joined', 'removed') then
    raise exception 'PT_BAD';
  end if;

  update public.play_testers
     set status = p_status,
         updated_at = now(),
         added_at = case
           when p_status in ('added', 'joined') then coalesce(added_at, now())
           when p_status in ('review', 'pending') then null
           else added_at
         end,
         joined_at = case
           when p_status = 'joined' then coalesce(joined_at, now())
           when p_status in ('review', 'pending', 'added') then null
           else joined_at
         end,
         sync_note = case
           when p_status in ('review', 'pending') then ''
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

-- ---------- 11. RPC admin cập nhật cấu hình settings.data.play_tester ----------
create or replace function public.admin_play_tester_cfg(p_cfg jsonb)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  t jsonb;
  v_on boolean := true;
  v_cap int := 2000;
  v_approve boolean := true;
  v_min_topup int := 100000;
  v_runner text := null;
  v_next_runner text := null;
  v_handover_after int := 3;
  v_set_approve_false boolean := false;
  v_new jsonb;
  s text;
  n int;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_cfg is null or jsonb_typeof(p_cfg) <> 'object' then
    raise exception 'PT_BAD';
  end if;

  t := public._play_tester_cfg();
  v_on := coalesce((t->>'on')::boolean, true);
  v_cap := coalesce((t->>'cap')::int, 2000);
  v_approve := coalesce((t->>'approve')::boolean, true);
  v_min_topup := coalesce((t->>'min_topup')::int, 100000);
  v_runner := nullif(btrim(coalesce(t->>'runner', '')), '');
  v_next_runner := nullif(btrim(coalesce(t->>'next_runner', '')), '');
  v_handover_after := coalesce((t->>'handover_after')::int, 3);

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

  if p_cfg ? 'approve' then
    if jsonb_typeof(p_cfg->'approve') <> 'boolean' then
      raise exception 'PT_BAD';
    end if;
    v_approve := (p_cfg->>'approve')::boolean;
    if not v_approve then
      v_set_approve_false := true;
    end if;
  end if;

  if p_cfg ? 'min_topup' then
    if jsonb_typeof(p_cfg->'min_topup') <> 'number' or coalesce(p_cfg->>'min_topup', '') !~ '^[0-9]{1,8}$' then
      raise exception 'PT_BAD';
    end if;
    n := (p_cfg->>'min_topup')::int;
    if n < 0 or n > 10000000 then
      raise exception 'PT_BAD';
    end if;
    v_min_topup := n;
  end if;

  if p_cfg ? 'runner' then
    if jsonb_typeof(p_cfg->'runner') = 'null' then
      v_runner := null;
    elsif jsonb_typeof(p_cfg->'runner') = 'string' then
      s := btrim(p_cfg->>'runner');
      if s = '' then
        v_runner := null;
      elsif s !~ '^[a-z0-9-]{1,32}$' then
        raise exception 'PT_BAD';
      else
        v_runner := s;
      end if;
    else
      raise exception 'PT_BAD';
    end if;
  end if;

  if p_cfg ? 'next_runner' then
    if jsonb_typeof(p_cfg->'next_runner') = 'null' then
      v_next_runner := null;
    elsif jsonb_typeof(p_cfg->'next_runner') = 'string' then
      s := btrim(p_cfg->>'next_runner');
      if s = '' then
        v_next_runner := null;
      elsif s !~ '^[a-z0-9-]{1,32}$' then
        raise exception 'PT_BAD';
      else
        v_next_runner := s;
      end if;
    else
      raise exception 'PT_BAD';
    end if;
  end if;

  if p_cfg ? 'handover_after' then
    if jsonb_typeof(p_cfg->'handover_after') <> 'number' or coalesce(p_cfg->>'handover_after', '') !~ '^[0-9]{1,2}$' then
      raise exception 'PT_BAD';
    end if;
    n := (p_cfg->>'handover_after')::int;
    if n < 0 or n > 50 then
      raise exception 'PT_BAD';
    end if;
    v_handover_after := n;
  end if;

  v_new := t || jsonb_build_object(
    'on', v_on,
    'cap', v_cap,
    'approve', v_approve,
    'min_topup', v_min_topup,
    'runner', v_runner,
    'next_runner', v_next_runner,
    'handover_after', v_handover_after
  );

  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_tester}', v_new, true)
   where id = 1;

  if v_set_approve_false then
    update public.play_testers
       set status = 'pending',
           sync_note = '',
           updated_at = now()
     where status = 'review';
  end if;

  return v_new;
end $function$;
revoke all on function public.admin_play_tester_cfg(jsonb) from public;
revoke all on function public.admin_play_tester_cfg(jsonb) from anon;
grant execute on function public.admin_play_tester_cfg(jsonb) to authenticated;

-- ---------- 12. Hai hàm service_role cho máy theo dõi (#49) ----------
create or replace function public.play_track_note_once(p_key text)
returns boolean
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  v_n int := 0;
begin
  if p_key is null or char_length(p_key) < 1 or char_length(p_key) > 120 then
    raise exception 'PT_BAD';
  end if;

  delete from public.play_track_notes
   where k not like 'm:%'
     and at < now() - interval '30 days';

  insert into public.play_track_notes(k)
  values (p_key)
  on conflict (k) do nothing;

  get diagnostics v_n = row_count;
  return v_n > 0;
end $function$;
revoke all on function public.play_track_note_once(text) from public;
revoke all on function public.play_track_note_once(text) from anon, authenticated;
grant execute on function public.play_track_note_once(text) to service_role;

create or replace function public.play_track_runner_set(p_runner text, p_next text, p_expect text)
returns jsonb
language plpgsql
security definer
set search_path to 'public'
as $function$
declare
  v_runner text := nullif(btrim(coalesce(p_runner, '')), '');
  v_next text := nullif(btrim(coalesce(p_next, '')), '');
  v_expect text := nullif(btrim(coalesce(p_expect, '')), '');
  v_data jsonb;
  v_pt jsonb;
  v_cur text;
begin
  if (v_runner is not null and v_runner !~ '^[a-z0-9-]{1,32}$')
     or (v_next is not null and v_next !~ '^[a-z0-9-]{1,32}$')
     or (v_expect is not null and v_expect !~ '^[a-z0-9-]{1,32}$') then
    raise exception 'PT_BAD';
  end if;

  select data into v_data
    from public.settings
   where id = 1
     for update;

  v_pt := case
    when jsonb_typeof(coalesce(v_data, '{}'::jsonb)->'play_tester') = 'object'
      then v_data->'play_tester'
    else '{}'::jsonb
  end;

  v_cur := nullif(btrim(coalesce(v_pt->>'runner', '')), '');

  if v_cur is distinct from v_expect then
    return jsonb_build_object('ok', false, 'runner', v_cur);
  end if;

  v_pt := v_pt || jsonb_build_object(
    'runner', v_runner,
    'next_runner', v_next,
    'switched_at', now()
  );

  update public.settings
     set data = jsonb_set(coalesce(data, '{}'::jsonb), '{play_tester}', v_pt, true)
   where id = 1;

  return jsonb_build_object(
    'ok', true,
    'runner', v_runner,
    'next_runner', v_next
  );
end $function$;
revoke all on function public.play_track_runner_set(text, text, text) from public;
revoke all on function public.play_track_runner_set(text, text, text) from anon, authenticated;
grant execute on function public.play_track_runner_set(text, text, text) to service_role;

-- ---------- 13. Chuyển dòng 'pending' hiện có sang 'review' — ĐÃ LÀM ở mục 4b (chỉ lần đầu nâng lên v114) ----------

commit;
notify pgrst, 'reload schema';
