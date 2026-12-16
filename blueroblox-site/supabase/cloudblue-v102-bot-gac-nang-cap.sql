-- =====================================================================================================
-- CloudBlue v102 (17/12/2026) — #204/#207 · BOT GÁC BẢO MẬT V102 (HẾT KHOÁ OAN) + HOÀN TIỀN NÂNG CẤP
--   Chạy lại nhiều lần an toàn (idempotent). Cuối file tự kiểm trong giao dịch phụ rồi ROLLBACK.
-- -----------------------------------------------------------------------------------------------------
-- Nội dung:
--   1. Bảng public.money_via_ok (RLS bật, không policy) gieo 32 tên cũ + 6 tên mới + _money_ok_via STABLE
--      + admin_money_via_list() + admin_money_via_set(p_via, p_kind, p_on, p_note).
--   2. _sec_money_trg() bản v102:
--      - Giữ nguyên từng chữ khối cảnh báo (v30).
--      - Thay khối (v29): bỏ khoá oan theo tên hàm lạ khi là hoa hồng giới thiệu hợp lệ (khớp ref_commissions
--        + tỷ lệ ≤ ceil(tiêu × (_ref_pct() + 1) / 100) + 1) → tự học vào money_via_ok + báo info via_new.
--      - Khách tự cộng cho chính mình: khoá + báo đỏ money_self khi via bắt đầu 'sql:' HOẶC (net > 0 và
--        via không có trong bảng với kind = 'self'). Hoàn lại đúng khoản vừa trừ (net ≤ 0) → không khoá.
--      - Công tắc settings.data.sec_autolock: 'on' (mặc định) khoá thật · 'alert' chỉ báo (không khoá).
--   3. sec_watch() bản v102: giữ nguyên 5 mục cũ + thêm (6) số dư âm · (7) money_gap (24h) · (8) money_drift.
--   4. Chỉ mục duy nhất topups(bank_ref) chống cộng trùng tiền nạp (bọc DO an toàn nếu còn trùng).
--   5. cloudphone_upgrade_fail(p_id uuid, p_why text) returns jsonb (chỉ service_role): hoàn tiền nâng cấp
--      lỗi về số dư, ghi sổ cp_sales, xoá pending_ram/pending_cpu, trừ paid, ghi lý do cho khách + báo info.
--   6. settings.data.sec_v = 102 + notify pgrst, 'reload schema'.
-- =====================================================================================================

-- ---------- 1. Bảng danh sách đường cộng tiền hợp lệ (money_via_ok) ----------
create table if not exists public.money_via_ok (
  via  text primary key,
  kind text not null default 'any' check (kind in ('any', 'self')),
  note text,
  at   timestamptz default now(),
  by   uuid
);

alter table public.money_via_ok enable row level security;
revoke all on table public.money_via_ok from public, anon, authenticated;

insert into public.money_via_ok (via, kind, note)
values
  ('_deliver',                 'any',  'v102 seed (32 cũ)'),
  ('_refund',                  'any',  'v102 seed (32 cũ)'),
  ('admin_adjust_balance',     'any',  'v102 seed (32 cũ)'),
  ('admin_assign_vps',         'any',  'v102 seed (32 cũ)'),
  ('admin_bank_in_assign',     'any',  'v102 seed (32 cũ)'),
  ('admin_deliver_order',      'any',  'v102 seed (32 cũ)'),
  ('admin_edit_order',         'any',  'v102 seed (32 cũ)'),
  ('admin_refund_order',       'any',  'v102 seed (32 cũ)'),
  ('admin_set_balance',        'any',  'v102 seed (32 cũ)'),
  ('admin_topup_approve',      'any',  'v102 seed (32 cũ)'),
  ('admin_user_ban',           'any',  'v102 seed (32 cũ)'),
  ('buy_product',              'any',  'v102 seed (32 cũ)'),
  ('cloudphone_disk_refund',   'any',  'v102 seed (32 cũ)'),
  ('cloudphone_order',         'any',  'v102 seed (32 cũ)'),
  ('cloudphone_order_custom',  'any',  'v102 seed (32 cũ)'),
  ('cloudphone_refund',        'any',  'v102 seed (32 cũ)'),
  ('cloudphone_renew',         'any',  'v102 seed (32 cũ)'),
  ('cloudphone_timeout_stuck', 'any',  'v102 seed (32 cũ)'),
  ('cloudphone_upgrade',       'any',  'v102 seed (32 cũ)'),
  ('credit_crypto',            'any',  'v102 seed (32 cũ)'),
  ('credit_play_topup',        'self', 'v102 seed (32 cũ · nạp Google Play)'),
  ('credit_topup',             'any',  'v102 seed (32 cũ)'),
  ('pc_admin_deliver',         'any',  'v102 seed (32 cũ)'),
  ('pc_admin_handover',        'any',  'v102 seed (32 cũ)'),
  ('pc_admin_rental_end',      'any',  'v102 seed (32 cũ)'),
  ('pc_buy',                   'any',  'v102 seed (32 cũ)'),
  ('pc_my_renew',              'any',  'v102 seed (32 cũ)'),
  ('pc_sell_tick',             'any',  'v102 seed (32 cũ)'),
  ('renew_vps',                'any',  'v102 seed (32 cũ)'),
  ('vm_admin_vps',             'any',  'v102 seed (32 cũ)'),
  ('vm_buy',                   'any',  'v102 seed (32 cũ)'),
  ('vm_my_renew',              'any',  'v102 seed (32 cũ)'),
  ('realphone_order',          'any',  'v102: thuê máy thật + hoa hồng'),
  ('realphone_renew',          'any',  'v102: gia hạn máy thật + hoa hồng'),
  ('realphone_order_test',     'any',  'v102: thuê thử máy thật'),
  ('cloudphone_order_test',    'any',  'v102: thuê thử Cloud Phone'),
  ('auto_renew_tick',          'any',  'v102: tự gia hạn + hoa hồng'),
  ('cloudphone_upgrade_fail',  'any',  'v102: hoàn tiền nâng cấp lỗi')
on conflict (via) do nothing;

-- Giữ nguyên chữ ký _money_ok_via(v text) returns boolean, chuyển sang STABLE đọc bảng money_via_ok
create or replace function public._money_ok_via(v text)
returns boolean
language sql
stable
security definer
set search_path = public
as $function$
  -- v102 (17/12/2026)
  select exists (select 1 from public.money_via_ok where via = coalesce(v, ''))
$function$;

create or replace function public.admin_money_via_list()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v102 (17/12/2026)
begin
  if not public.is_admin() then raise exception 'NOT_ADMIN'; end if;
  return coalesce((
    select jsonb_agg(
      jsonb_build_object('via', m.via, 'kind', m.kind, 'note', m.note, 'at', m.at, 'by', p.username)
      order by m.via
    )
    from public.money_via_ok m
    left join public.profiles p on p.id = m.by
  ), '[]'::jsonb);
end $function$;

revoke all on function public.admin_money_via_list() from public, anon;
grant execute on function public.admin_money_via_list() to authenticated;

create or replace function public.admin_money_via_set(
  p_via  text,
  p_kind text default 'any',
  p_on   boolean default true,
  p_note text default null
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
-- v102 (17/12/2026)
declare
  v_via  text := left(trim(coalesce(p_via, '')), 120);
  v_kind text := lower(trim(coalesce(p_kind, 'any')));
  v_note text := left(trim(coalesce(p_note, '')), 200);
begin
  if not public.is_admin() then raise exception 'NOT_ADMIN'; end if;
  if v_via = '' or v_via like 'sql:%' then raise exception 'BAD_VIA'; end if;
  if v_kind not in ('any', 'self') then raise exception 'BAD_KIND'; end if;
  if coalesce(p_on, true) then
    insert into public.money_via_ok(via, kind, note, at, by)
    values (v_via, v_kind, nullif(v_note, ''), now(), auth.uid())
    on conflict (via) do update
      set kind = excluded.kind,
          note = coalesce(excluded.note, public.money_via_ok.note),
          at   = now(),
          by   = auth.uid();
    return jsonb_build_object('ok', true, 'via', v_via, 'kind', v_kind, 'on', true);
  else
    delete from public.money_via_ok where via = v_via;
    return jsonb_build_object('ok', true, 'via', v_via, 'on', false);
  end if;
end $function$;

revoke all on function public.admin_money_via_set(text, text, boolean, text) from public, anon;
grant execute on function public.admin_money_via_set(text, text, boolean, text) to authenticated;

-- ---------- 2. _sec_money_trg() bản v102 ----------
create or replace function public._sec_money_trg()
returns trigger
language plpgsql
security definer
set search_path = public
as $function$
-- v102 (17/12/2026)
declare
  u profiles;
  dy text := to_char(now() at time zone 'Asia/Ho_Chi_Minh', 'YYYYMMDD');
  nm text; ad text; amt text;
  v_via text := coalesce(new.via, '');
  v_is_sql boolean := coalesce(new.via, '') like 'sql:%';
  v_cust boolean;
  v_lock_mode text;
  v_do_lock boolean;
  v_sfx text;
  v_net bigint := 0;
  v_spend bigint := 0;
  v_ref_ok boolean := false;
  v_self_ok boolean := false;
  v_data jsonb;
begin
  -- (v102) 🚨 Kiểm soát dòng cộng số dư theo hành vi thực tế (không khoá oan hoa hồng giới thiệu)
  if new.field = 'balance' and new.delta > 0 then
    v_lock_mode := lower(coalesce(nullif((select data ->> 'sec_autolock' from public.settings where id = 1), ''), 'on'));
    v_do_lock := v_lock_mode <> 'alert';
    v_sfx := case when v_do_lock then '' else ' (chế độ chỉ báo — CHƯA khoá)' end;
    -- role NULL (pg_cron / SQL Editor) KHÔNG phải khách — coalesce để không rơi nhầm vào nhánh 'khách tự cộng'
    v_cust := coalesce(new.role in ('authenticated', 'anon'), false)
      and not exists (select 1 from public.profiles where id = new.actor and role = 'admin' and not locked);

    if new.actor is not null and new.user_id <> new.actor then
      select coalesce(-sum(delta), 0) into v_spend
        from public.money_log
       where user_id = new.actor and field = 'balance' and delta < 0 and at = new.at;
    end if;
    if new.actor is null or new.user_id = new.actor then
      select coalesce(sum(delta), 0) into v_net
        from public.money_log
       where user_id = new.user_id and field = 'balance' and at = new.at;
    end if;

    v_data := jsonb_build_object(
      'log_id', new.id,
      'via', new.via,
      'delta', new.delta,
      'net', v_net,
      'spend', v_spend,
      'actor', new.actor,
      'role', new.role,
      'ip', new.ip
    );

    if not v_cust then
      -- Không phải khách (service_role / admin / SQL editor): via lạ → báo đỏ money_odd, KHÔNG khoá
      if not public._money_ok_via(new.via) then
        perform public._alert('crit', 'money_odd', new.user_id,
          '🚨 Số dư tăng ' || new.delta || 'đ bằng đường lạ (' || coalesce(new.via, '?') || ', vai trò ' || coalesce(new.role, 'SQL editor') || ')',
          v_data, 'money_odd:' || new.id);
      end if;
    elsif new.actor is not null and new.user_id <> new.actor then
      -- Khách cộng cho NGƯỜI KHÁC: hợp lệ nếu khớp hoa hồng giới thiệu ref_commissions + không vượt tỷ lệ
      -- Bằng chứng: dòng ref_commissions do _ref_pay ghi TRONG CÙNG giao dịch (khách không có quyền ghi bảng này),
      -- đúng người giới thiệu / người mua / số tiền, và hoa hồng ≤ tỷ lệ × phần tính hoa hồng (base) của chính dòng đó.
      -- Không dựa vào số dư bị trừ (đơn trả bằng Blue / mã giảm giá có thể trừ ít hơn giá tính hoa hồng → khoá oan).
      v_ref_ok := (not v_is_sql)
        and exists (
          select 1 from public.ref_commissions rc
           where rc.referrer_id = new.user_id
             and rc.referee_id = new.actor
             and rc.amount = new.delta
             and rc.created_at = new.at
             and rc.amount <= ceil(coalesce(rc.base, rc.topup_amount, 0) * (coalesce(rc.pct, public._ref_pct()) + 1) / 100.0)::bigint + 1
        );
      if v_ref_ok then
        if v_via <> '' and not public._money_ok_via(v_via) then
          insert into public.money_via_ok(via, kind, note)
          values (v_via, 'any', 'tự học: hoa hồng')
          on conflict (via) do nothing;
          perform public._alert('info', 'via_new', new.user_id,
            'ℹ️ Bot tự học đường hoa hồng hợp lệ mới: ' || v_via || ' (+' || new.delta || 'đ)',
            v_data, 'via_new:' || v_via);
        end if;
      else
        perform public._alert('crit', 'money_odd', new.user_id,
          '🚨 Số dư tăng ' || new.delta || 'đ cho tài khoản khác bất thường (' || coalesce(new.via, '?') || ', tiêu ' || v_spend || 'đ)' || v_sfx,
          v_data, 'money_odd:' || new.id);
        if v_do_lock then
          perform public._auto_lock(new.user_id, 'Bot: số dư tăng bất thường từ tài khoản khác (' || coalesce(new.via, '?') || ')');
          perform public._auto_lock(new.actor, 'Bot: gây ra lần cộng tiền bất thường cho tài khoản khác');
        end if;
      end if;
    else
      -- Khách TỰ CỘNG cho chính mình (user_id = actor hoặc actor null với vai trò khách)
      v_self_ok := exists (select 1 from public.money_via_ok where via = v_via and kind = 'self');
      if v_is_sql or (v_net > 0 and not v_self_ok) then
        perform public._alert('crit', 'money_self', new.user_id,
          '🚨 Khách tự cộng số dư +' || new.delta || 'đ (ròng ' || v_net || 'đ, qua ' || coalesce(new.via, '?') || ')' || v_sfx,
          v_data, 'money_self:' || new.id);
        if v_do_lock then
          perform public._auto_lock(new.user_id, 'Bot: tự cộng số dư bất thường (' || coalesce(new.via, '?') || ')');
        end if;
      end if;
    end if;
  end if;

  -- (v30) 🔔 tiền / Blue THẬT của khách lớn bất thường → web luôn có thông báo nếu có tiền thật tăng lớn
  if coalesce(new.delta, 0) > 0 and new.field in ('balance', 'blue') then
    select * into u from profiles where id = new.user_id;
    if found and coalesce(u.role, '') <> 'admin' then
      nm := coalesce(nullif(u.username, ''), left(new.user_id::text, 8));
      amt := replace(to_char(new.delta, 'FM999,999,999,999'), ',', '.');
      if new.field = 'balance' and coalesce(new.after, 0) >= 1000000 then
        perform _alert('warn', 'money_big', new.user_id,
          '💰 Số dư khách ' || nm || ' lên ' || replace(to_char(new.after, 'FM999,999,999,999'), ',', '.') || 'đ (vừa +' || amt || 'đ qua ' || coalesce(new.via, '?') || ')',
          jsonb_build_object('log_id', new.id, 'via', new.via, 'delta', new.delta, 'after', new.after, 'actor', new.actor),
          'money_big:' || new.user_id || ':' || dy);
      end if;
      if new.field = 'balance' and new.delta >= 500000 then
        perform _alert('warn', 'money_jump', new.user_id,
          '💸 Khách ' || nm || ' vừa được cộng ' || amt || 'đ một lần (qua ' || coalesce(new.via, '?') || ') — số dư ' || replace(to_char(coalesce(new.after, 0), 'FM999,999,999,999'), ',', '.') || 'đ',
          jsonb_build_object('log_id', new.id, 'via', new.via, 'delta', new.delta, 'after', new.after, 'actor', new.actor),
          'money_jump:' || new.id);
      end if;
      if new.field = 'blue' and coalesce(new.after, 0) >= 3000 then
        perform _alert('warn', 'blue_big', new.user_id,
          '💎 Blue khách ' || nm || ' lên ' || replace(to_char(new.after, 'FM999,999,999,999'), ',', '.') || ' (vừa +' || amt || ' qua ' || coalesce(new.via, '?') || ')',
          jsonb_build_object('log_id', new.id, 'via', new.via, 'delta', new.delta, 'after', new.after, 'actor', new.actor),
          'blue_big:' || new.user_id || ':' || dy);
      end if;
      if coalesce(new.via, '') like 'admin%' then
        select coalesce(nullif(username, ''), left(id::text, 8)) into ad from profiles where id = new.actor;
        perform _alert('info', 'admin_credit', new.user_id,
          '🧾 Admin ' || coalesce(ad, 'SQL editor') || ' cộng tay +' || amt || case when new.field = 'blue' then ' Blue' else 'đ' end
            || ' cho ' || nm || ' (' || new.via || ')',
          jsonb_build_object('log_id', new.id, 'via', new.via, 'field', new.field, 'delta', new.delta, 'after', new.after, 'actor', new.actor),
          'admin_credit:' || new.id);
      end if;
    end if;
  end if;
  return null;
exception when others then
  raise warning 'sec money bỏ qua: %', sqlerrm; return null;
end $function$;

-- ---------- 3. sec_watch() bản v102 (giữ 5 mục cũ + thêm mục 6, 7, 8) ----------
create or replace function public.sec_watch()
returns json
language plpgsql
security definer
set search_path = public
as $function$
-- v102 (17/12/2026)
declare
  c jsonb := _blue_cfg(); rw record; n_new int := 0; n_hold int := 0; brk boolean := false; issued bigint;
  hr text := to_char(now(), 'YYYYMMDDHH24');
  dy text := to_char(now() at time zone 'Asia/Ho_Chi_Minh', 'YYYYMMDD'); k int;
  v_do_lock boolean := lower(coalesce(nullif((select data ->> 'sec_autolock' from public.settings where id = 1), ''), 'on')) <> 'alert';
  v_sfx text := case when v_do_lock then '' else ' (chế độ chỉ báo — CHƯA khoá)' end;
begin
  if _jwt_role() in ('authenticated', 'anon') and not is_admin() then raise exception 'NOT_ADMIN'; end if;
  begin perform _trial_sweep(); exception when others then null; end;   -- v35: máy dùng thử hết giờ → xoá
  -- 1) Blue lệch sổ → giữ Blue + báo đỏ
  for rw in select p.id, p.username, p.blue, coalesce(l.s, 0) led from profiles p
              left join (select user_id, sum(delta) s from blue_ledger group by user_id) l on l.user_id = p.id
             where p.blue <> coalesce(l.s, 0) loop
    if _alert('crit', 'blue_mismatch', rw.id, '🚨 Blue lệch sổ: ' || rw.username || ' có ' || rw.blue || ' Blue nhưng sổ ghi ' || rw.led || ' — đã GIỮ Blue',
              jsonb_build_object('blue', rw.blue, 'ledger', rw.led), 'blue_mismatch:' || rw.id || ':' || rw.blue) then
      n_new := n_new + 1;
    end if;
    update profiles set blue_hold = true where id = rw.id and not blue_hold and role <> 'admin';
  end loop;
  -- 2) cụm clone: ≥ 3 tài khoản cùng 1 THIẾT BỊ cùng nhận Blue trong 24 giờ → giữ Blue cả cụm
  for rw in select x.ip, array_agg(distinct x.user_id) us from user_ips x
             where x.ip like 'dev:%' and x.last_at > now() - interval '24 hours'
               and exists (select 1 from blue_ledger l where l.user_id = x.user_id and l.delta > 0 and l.kind in ('checkin', 'streak', 'task', 'ref') and l.created_at > now() - interval '24 hours')
             group by x.ip having count(distinct x.user_id) >= 3 loop
    update profiles set blue_hold = true where id = any(rw.us) and not blue_hold and role <> 'admin';
    get diagnostics k = row_count; if k > 0 then n_hold := n_hold + 1; end if;
    if _alert('warn', 'clone_device', null, '👥 ' || array_length(rw.us, 1) || ' tài khoản cùng 1 THIẾT BỊ cùng cày Blue: '
              || (select string_agg(username, ', ') from profiles where id = any(rw.us)) || ' — đã GIỮ Blue cả cụm',
              jsonb_build_object('dev', rw.ip, 'users', to_jsonb(rw.us)), 'clone_dev:' || rw.ip || ':' || dy) then n_new := n_new + 1; end if;
  end loop;
  -- 3) ≥ 5 tài khoản cùng 1 MẠNG cùng nhận Blue trong 24 giờ → chỉ báo (mạng di động có thể dùng chung IP)
  for rw in select x.ip, array_agg(distinct x.user_id) us from user_ips x
             where x.ip not like 'dev:%' and x.last_at > now() - interval '24 hours'
               and exists (select 1 from blue_ledger l where l.user_id = x.user_id and l.delta > 0 and l.kind in ('checkin', 'streak', 'task', 'ref') and l.created_at > now() - interval '24 hours')
             group by x.ip having count(distinct x.user_id) >= 5 loop
    if _alert('warn', 'clone_ip', null, '🌐 ' || array_length(rw.us, 1) || ' tài khoản cùng 1 mạng (' || rw.ip || ') cùng nhận Blue: '
              || (select string_agg(username, ', ') from profiles where id = any(rw.us)) || ' — xem 🛡️ Bảo mật',
              jsonb_build_object('ip', rw.ip, 'users', to_jsonb(rw.us)), 'clone_ip:' || rw.ip || ':' || dy) then n_new := n_new + 1; end if;
  end loop;
  -- 4) cầu dao: Blue phát ra trong 60 phút vượt ngưỡng → TẮT Tích Blue
  select coalesce(sum(delta), 0) into issued from blue_ledger
   where delta > 0 and kind in ('checkin', 'streak', 'task', 'ref', 'cashback') and created_at > now() - interval '60 minutes';
  if coalesce((c->>'on')::boolean, true) and issued > coalesce((c->>'breaker_hour')::bigint, 30000) then
    update blue_settings set data = data || '{"on": false}'::jsonb, updated_at = now() where id = 1;
    brk := true;
    if _alert('crit', 'blue_breaker', null, '⛔ Blue phát ra ' || issued || ' trong 60 phút (ngưỡng ' || (c->>'breaker_hour') || ') — bot đã TẮT Tích Blue. Soát rồi bật lại ở 🎁 Khuyến mãi › 💎 Tích Blue.',
              jsonb_build_object('issued', issued), 'breaker:' || hr) then n_new := n_new + 1; end if;
  end if;
  -- 5) tiền về chưa gán quá 30 phút → nhắc (1 lần / ngày / khoản)
  for rw in select id, amount from bank_in where state = 'unmatched' and at < now() - interval '30 minutes' loop
    if _alert('info', 'bank_wait', null, '⏳ Còn khoản tiền về ' || rw.amount || 'đ chưa gán cho khách nào', jsonb_build_object('bank_in', rw.id),
              'bank_wait:' || rw.id || ':' || dy) then n_new := n_new + 1; end if;
  end loop;
  -- 6) (v102) số dư âm → báo đỏ + khoá (theo công tắc sec_autolock), 1 lần / người / ngày
  for rw in select id, username, balance from profiles where coalesce(balance, 0) < 0 and coalesce(role, '') <> 'admin' loop
    if _alert('crit', 'neg_balance', rw.id,
              '🚨 Số dư âm: ' || coalesce(nullif(rw.username, ''), left(rw.id::text, 8)) || ' đang ' || rw.balance || 'đ' || v_sfx,
              jsonb_build_object('balance', rw.balance), 'neg_balance:' || rw.id || ':' || dy) then
      n_new := n_new + 1;
    end if;
    if v_do_lock then
      perform _auto_lock(rw.id, 'Bot: số dư âm (' || rw.balance || 'đ)');
    end if;
  end loop;
  -- 7) (v102) trong 24 giờ, before dòng balance ≠ after dòng liền trước cùng người → báo đỏ money_gap (không khoá), 1 lần / người / ngày
  for rw in
    with seq as (
      select user_id, id, at, before, after,
             lag(after) over (partition by user_id order by id) as prev_after
        from money_log
       where field = 'balance' and at >= now() - interval '48 hours'
    )
    select distinct on (s.user_id) s.user_id, p.username, s.id as log_id, s.prev_after, s.before, s.after
      from seq s
      left join profiles p on p.id = s.user_id
     where s.at >= now() - interval '24 hours'
       and s.prev_after is not null
       and s.before is distinct from s.prev_after
     order by s.user_id, s.id desc
  loop
    if _alert('crit', 'money_gap', rw.user_id,
              '🚨 Lệch chuỗi nhật ký tiền: ' || coalesce(nullif(rw.username, ''), left(rw.user_id::text, 8))
                || ' dòng #' || rw.log_id || ' (trước ' || coalesce(rw.before::text, '?') || ' ≠ sau dòng kề ' || coalesce(rw.prev_after::text, '?') || ')',
              jsonb_build_object('log_id', rw.log_id, 'before', rw.before, 'prev_after', rw.prev_after),
              'money_gap:' || rw.user_id || ':' || dy) then
      n_new := n_new + 1;
    end if;
  end loop;
  -- 8) (v102) profiles.balance ≠ after dòng balance mới nhất → báo đỏ money_drift (không khoá), 1 lần / người / ngày
  for rw in
    with latest as (
      select distinct on (user_id) user_id, id as log_id, after
        from money_log
       where field = 'balance'
       order by user_id, id desc
    )
    select p.id, p.username, p.balance, l.log_id, l.after
      from latest l
      join profiles p on p.id = l.user_id
     where coalesce(p.role, '') <> 'admin'
       and p.balance is distinct from l.after
  loop
    if _alert('crit', 'money_drift', rw.id,
              '🚨 Số dư lệch sổ nhật ký: ' || coalesce(nullif(rw.username, ''), left(rw.id::text, 8))
                || ' hiện ' || coalesce(rw.balance::text, '?') || 'đ nhưng sổ cuối #' || rw.log_id || ' ghi ' || coalesce(rw.after::text, '?') || 'đ',
              jsonb_build_object('log_id', rw.log_id, 'balance', rw.balance, 'log_after', rw.after),
              'money_drift:' || rw.id || ':' || dy) then
      n_new := n_new + 1;
    end if;
  end loop;
  return json_build_object('ok', true, 'new_alerts', n_new, 'held_groups', n_hold, 'breaker', brk, 'blue_issued_1h', issued);
end $function$;

-- ---------- 4. Chống cộng trùng tiền nạp: chỉ mục duy nhất topups(bank_ref) ----------
do $v102_idx$
declare
  v_dup int := 0;
begin
  select count(*) into v_dup
    from (
      select bank_ref
        from public.topups
       where status = 'done'
         and coalesce(bank_ref, '') <> ''
         and coalesce(via, '') <> 'manual'
       group by bank_ref
      having count(*) > 1
    ) d;
  if v_dup > 0 then
    raise notice 'v102: còn % mã bank_ref trùng ở topups (status=done, via<>manual) — bỏ qua tạo chỉ mục duy nhất, cần soát trước', v_dup;
  else
    execute 'create unique index if not exists topups_bank_ref_done_uq on public.topups (bank_ref) where status = ''done'' and coalesce(bank_ref, '''') <> '''' and coalesce(via, '''') <> ''manual''';
  end if;
end $v102_idx$;

-- ---------- 5. Hoàn tiền khi máy chủ nâng cấp cấu hình lỗi (cloudphone_upgrade_fail) ----------
create or replace function public.cloudphone_upgrade_fail(p_id uuid, p_why text default null)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
-- v102 (17/12/2026) · #207
declare
  m public.cloud_phones;
  s public.cp_sales;
  v_pram int;
  v_pcpu int;
  v_amt bigint := 0;
  v_amt_txt text;
  v_why text;
  v_err text;
begin
  select * into m from public.cloud_phones where id = p_id for update;
  if not found or (m.pending_ram is null and m.pending_cpu is null) then
    return jsonb_build_object('ok', false, 'refunded', 0);
  end if;

  v_pram := coalesce(m.pending_ram, m.ram);
  v_pcpu := coalesce(m.pending_cpu, m.cpu);

  select * into s
    from public.cp_sales
   where phone_id = m.id
     and kind = 'upgrade'
     and ram = v_pram
     and cpu = v_pcpu
   order by created_at desc, id desc
   limit 1;

  v_amt := greatest(0, coalesce(s.amount, 0));

  if v_amt > 0 then
    update public.profiles
       set balance = balance + v_amt
     where id = m.user_id;

    insert into public.cp_sales(user_id, phone_id, kind, android, ram, cpu, amount, base, promo, note)
    values (m.user_id, m.id, 'refund', m.android, v_pram, v_pcpu, -v_amt, -coalesce(s.base, v_amt), s.promo,
            left('Hoàn tiền nâng cấp lỗi: ' || coalesce(nullif(trim(p_why), ''), 'máy chủ bận'), 120));
  end if;

  v_amt_txt := replace(to_char(v_amt, 'FM999,999,999,999'), ',', '.');
  v_why := left(coalesce(nullif(trim(p_why), ''), 'máy chủ không đủ tài nguyên'), 80);
  v_err := 'Nâng cấp lên ' || v_pram || 'GB · ' || v_pcpu || ' nhân chưa làm được (' || v_why || ') — đã hoàn '
           || v_amt_txt || 'đ vào số dư. Máy vẫn chạy cấu hình cũ, bạn thử lại sau.';

  update public.cloud_phones
     set pending_ram = null,
         pending_cpu = null,
         paid = greatest(0, coalesce(paid, 0) - v_amt),
         error = left(v_err, 400),
         updated_at = now()
   where id = m.id;

  begin
    perform public._alert('info', 'cp_upg_fail', m.user_id,
      '↩️ ' || coalesce(m.name, left(m.id::text, 8)) || ': ' || v_err,
      jsonb_build_object('phone_id', m.id, 'refunded', v_amt, 'ram', v_pram, 'cpu', v_pcpu, 'why', v_why),
      'cp_upg_fail:' || m.id || ':' || floor(extract(epoch from clock_timestamp()))::bigint);
  exception when others then null;
  end;

  return jsonb_build_object('ok', true, 'refunded', v_amt);
end $function$;

revoke all on function public.cloudphone_upgrade_fail(uuid, text) from public, anon, authenticated;
grant execute on function public.cloudphone_upgrade_fail(uuid, text) to service_role;

-- ---------- 6. Ghi dấu settings.data.sec_v = 102 ----------
update public.settings
   set data = coalesce(data, '{}'::jsonb) || '{"sec_v": 102}'::jsonb
 where id = 1;

notify pgrst, 'reload schema';

-- ---------- 7. Tự kiểm an toàn trong giao dịch phụ rồi ROLLBACK ----------
do $v102_test$
declare
  v_cnt int;
  v_ok1 boolean;
  v_ok2 boolean;
  v_sec int;
  v_res jsonb;
begin
  begin
    select count(*) into v_cnt from public.money_via_ok;
    if v_cnt < 38 then
      raise exception 'v102 self-test FAIL: money_via_ok chỉ có % dòng (cần ≥ 38)', v_cnt;
    end if;

    v_ok1 := public._money_ok_via('realphone_order') and public._money_ok_via('cloudphone_upgrade_fail') and public._money_ok_via('auto_renew_tick');
    v_ok2 := public._money_ok_via('__khong_ton_tai_v102__');
    if not v_ok1 or v_ok2 then
      raise exception 'v102 self-test FAIL: _money_ok_via sai (ok1=%, ok2=%)', v_ok1, v_ok2;
    end if;

    select (data->>'sec_v')::int into v_sec from public.settings where id = 1;
    if coalesce(v_sec, 0) <> 102 then
      raise exception 'v102 self-test FAIL: settings.data.sec_v = % (kỳ vọng 102)', v_sec;
    end if;

    -- Thử cloudphone_upgrade_fail với UUID không tồn tại → {ok: false, refunded: 0}
    v_res := public.cloudphone_upgrade_fail('00000000-0000-0000-0000-000000000000'::uuid, 'test');
    if coalesce((v_res->>'ok')::boolean, true) is not false then
      raise exception 'v102 self-test FAIL: cloudphone_upgrade_fail(fake) = %', v_res;
    end if;

    -- Thử ghi tạm vào money_via_ok rồi chủ động hoàn tác giao dịch phụ
    insert into public.money_via_ok(via, kind, note) values ('__v102_probe__', 'self', 'rollback test');
    if not public._money_ok_via('__v102_probe__') then
      raise exception 'v102 self-test FAIL: không đọc được dòng vừa thêm';
    end if;

    raise exception '__v102_rollback_ok__';
  exception when others then
    if sqlerrm <> '__v102_rollback_ok__' then
      raise;
    end if;
    raise notice 'v102 self-test: ĐẠT TOÀN BỘ (% via hợp lệ, sec_v=102, đã ROLLBACK dữ liệu thử)', v_cnt;
  end;
end $v102_test$;
