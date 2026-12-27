-- =====================================================================================================
-- CloudBlue v123 (27/12/2026) — PROXY DÂN CƯ: XOAY IP + RỬA IP + CHẶN CỜ BẠC / LỪA ĐẢO
-- -----------------------------------------------------------------------------------------------------
-- Mục đích:
--   1. Thêm cột cấu hình xoay IP (rot_mode, rot_min, rot_clean), khoá vi phạm (locked_at, lock_reason)
--      và ghi nhận vi phạm (abuse_hits, abuse_last, abuse_at) trên public.px_proxies;
--      thêm cột block (jsonb) trên public.px_settings.
--   2. Cập nhật px_host_sync: lọc bỏ proxy bị khoá, gửi cấu hình xoay/rửa IP (rm, ri, rc) và khối
--      chặn (blk), đồng thời nhận báo cáo vi phạm p_report->'abuse' từ máy chủ.
--   3. Cập nhật px_my (v65): trả thêm rot_mode, rot_min, rot_clean, locked, lock_reason, chk;
--      ẩn rot/iplink/chk khi proxy bị khoá.
--   4. Cập nhật px_my_renew: chặn gia hạn proxy bị khoá (LOCKED).
--   5. Thêm 4 hàm mới: px_my_rot, px_admin_block, px_admin_abuse, px_admin_lock.
--
-- Chạy lại nhiều lần an toàn (idempotent).
-- =====================================================================================================

begin;

-- ---------- 1. Cột mới & ràng buộc ----------
alter table public.px_proxies
  add column if not exists rot_mode text not null default 'keep',
  add column if not exists rot_min int,
  add column if not exists rot_clean boolean not null default true,
  add column if not exists locked_at timestamptz,
  add column if not exists lock_reason text,
  add column if not exists abuse_hits int not null default 0,
  add column if not exists abuse_last text,
  add column if not exists abuse_at timestamptz;

do $$
begin
  if not exists (
    select 1 from pg_constraint
     where conrelid = 'public.px_proxies'::regclass and conname = 'px_proxies_rot_mode_chk'
  ) then
    alter table public.px_proxies
      add constraint px_proxies_rot_mode_chk check (rot_mode in ('keep', 'auto', 'conn'));
  end if;
  if not exists (
    select 1 from pg_constraint
     where conrelid = 'public.px_proxies'::regclass and conname = 'px_proxies_rot_min_chk'
  ) then
    alter table public.px_proxies
      add constraint px_proxies_rot_min_chk check (rot_min is null or rot_min between 5 and 1440);
  end if;
end $$;

alter table public.px_settings
  add column if not exists block jsonb not null default '{"on":true,"lock":5,"d":[],"w":[],"a":[]}'::jsonb;

-- ---------- 2. Thay px_host_sync ----------
CREATE OR REPLACE FUNCTION public.px_host_sync(p_secret text, p_report jsonb DEFAULT '{}'::jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare h vm_hosts; s px_settings; x px_hosts; k text; v text; n int := 0; g int; users jsonb; ppp jsonb := null;
        ab_v jsonb; ab_n int := 0; ab_hits int; ab_dom text; ab_why text; ab_lock boolean;
begin
  h := _vm_host_by(p_secret);
  if h.id is null then return jsonb_build_object('ok', false, 'err', 'BAD_SECRET'); end if;
  select * into s from px_settings where id = 1;
  insert into px_hosts(host) values (h.id) on conflict (host) do nothing;
  select * into x from px_hosts where host = h.id for update;
  if jsonb_typeof(p_report) = 'object' then
    if coalesce(p_report->>'pk', '') ~ '^[A-Za-z0-9+/=]{60,200}$' then x.pk := p_report->>'pk'; end if;
    if coalesce(p_report->>'ver', '') <> '' then x.ver := left(p_report->>'ver', 20); end if;
    if jsonb_typeof(p_report->'ppp_ok') = 'number' then
      g := (p_report->>'ppp_ok')::numeric::int;
      if g = x.ppp_gen and x.ppp_gen > 0 then x.ppp_ok := g; x.ppp_enc := null; x.ppp_err := null; end if;
    end if;
    if coalesce(p_report->>'ppp_err', '') <> '' and x.ppp_enc is not null then x.ppp_err := left(p_report->>'ppp_err', 200); end if;
    if jsonb_typeof(p_report->'units') = 'object' and pg_column_size(p_report->'units') < 200000 then
      for k, v in select * from jsonb_each_text(p_report->'units') loop
        n := n + 1; exit when n > 4000;
        continue when k !~ '^(s[0-9]{1,5}|[0-9]{1,2})$' or length(v) > 64;
        update px_proxies set exit_ip = v
         where host = h.id and kind = case when k like 's%' then 'v6' else 'v4' end and unit = k and status = 'active' and exit_ip is distinct from v;
      end loop;
    end if;
    if jsonb_typeof(p_report->'abuse') = 'object' and pg_column_size(p_report->'abuse') < 100000 then
      for k, ab_v in select * from jsonb_each(p_report->'abuse') loop
        ab_n := ab_n + 1; exit when ab_n > 500;
        continue when k !~ '^px[a-z0-9]{6,30}$' or jsonb_typeof(ab_v) <> 'object';
        ab_hits := case when jsonb_typeof(ab_v->'n') = 'number' then least(100000, greatest(0, floor((ab_v->>'n')::numeric)))::int else 0 end;
        ab_dom := left(regexp_replace(lower(coalesce(ab_v->>'d', '')), '[^a-z0-9.-]', '', 'g'), 120);
        ab_why := case coalesce(ab_v->>'why', '') when 'gambling' then 'cờ bạc' when 'scam' then 'lừa đảo' else 'bị cấm' end;
        ab_lock := (jsonb_typeof(ab_v->'lock') = 'boolean' and (ab_v->>'lock')::boolean);
        continue when ab_hits = 0 and not ab_lock;                                   -- không có lần mới → không đổi mốc abuse_at
        update px_proxies
           set abuse_hits = abuse_hits + ab_hits,
               abuse_last = case when ab_dom <> '' then ab_dom else abuse_last end,
               abuse_at = now(),
               locked_at = case when ab_lock and locked_at is null then now() else locked_at end,
               lock_reason = case when ab_lock and locked_at is null
                 then left('Tự khoá: vào trang ' || ab_why || ' ' || coalesce(nullif(ab_dom, ''), abuse_last, '') || ' nhiều lần', 200)
                 else lock_reason end
         where host = h.id and username = k and status = 'active';
      end loop;
    end if;
  end if;
  update px_hosts set pk = x.pk, ver = x.ver, ppp_ok = x.ppp_ok, ppp_enc = x.ppp_enc, ppp_err = x.ppp_err, synced_at = now() where host = h.id;
  if h.status = 'new' then return jsonb_build_object('ok', true, 'users', '[]'::jsonb); end if;
  select coalesce(jsonb_agg(jsonb_strip_nulls(jsonb_build_object('u', p.username, 'p', p.password, 'k', p.kind, 'n', p.unit,
           'x', floor(extract(epoch from p.expires_at))::bigint, 's', p.share, 'r', case when p.share = 1 then p.rot end,
           'rm', case when p.share = 1 then p.rot_mode end,
           'ri', case when p.share = 1 and p.rot_mode = 'auto' then p.rot_min end,
           'rc', case when p.share = 1 then p.rot_clean end)) order by p.id), '[]'::jsonb)
    into users from px_proxies p where p.host = h.id and p.status = 'active' and p.expires_at > now() and p.locked_at is null;
  if x.ppp_enc is not null and x.ppp_gen > x.ppp_ok then ppp := jsonb_build_object('gen', x.ppp_gen, 'enc', x.ppp_enc); end if;
  return jsonb_build_object('ok', true, 'users', users, 'bw', s.bw_kbps, 'fb4', s.fb4, 'sale4', s.sale4, 'maxc', s.max_conns,
                            'self', case when h.pub_ip is null then '[]'::jsonb else jsonb_build_array(h.pub_ip::text) end, 'ppp', ppp,
                            'blk', coalesce(s.block, '{"on":true,"lock":5,"d":[],"w":[],"a":[]}'::jsonb));
end $function$;

-- ---------- 3. Thay px_my ----------
CREATE OR REPLACE FUNCTION public.px_my()
 RETURNS jsonb
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; items jsonb;
begin
  if auth.uid() is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into s from px_settings where id = 1;
  select coalesce(jsonb_agg(jsonb_build_object('id', p.id, 'kind', p.kind, 'share', p.share, 'host', _px_ep(s, h), 'port', s.pub_port,
           'user', p.username, 'pass', p.password, 'ip', coalesce(p.exit_ip, ''), 'label', coalesce(p.label, ''),
           'until', p.expires_at, 'expired', p.expires_at <= now(), 'delete_at', p.expires_at + make_interval(hours => s.grace_h),
           'rot', case when p.locked_at is null and p.share = 1 and p.rot is not null and _px_ep(s, h) <> '' then 'http://' || _px_ep(s, h) || ':' || s.pub_port || '/rotate?key=' || p.rot end,
           'iplink', case when p.locked_at is null and p.share = 1 and p.rot is not null and _px_ep(s, h) <> '' then 'http://' || _px_ep(s, h) || ':' || s.pub_port || '/ip?key=' || p.rot end,
           'chk', case when p.locked_at is null and p.share = 1 and p.rot is not null and _px_ep(s, h) <> '' then 'http://' || _px_ep(s, h) || ':' || s.pub_port || '/check?key=' || p.rot end,
           'rot_mode', p.rot_mode, 'rot_min', p.rot_min, 'rot_clean', p.rot_clean,
           'locked', (p.locked_at is not null), 'lock_reason', p.lock_reason,
           'online', h.last_seen > now() - interval '3 minutes',
           'prices', coalesce(s.prices->p.kind->(p.share::text), '{}'::jsonb), 'created_at', p.created_at) order by p.id desc), '[]'::jsonb)
    into items from px_proxies p join vm_hosts h on h.id = p.host
   where p.user_id = auth.uid() and p.status = 'active' and p.expires_at > now() - make_interval(hours => s.grace_h);
  return jsonb_build_object('items', items, 'sell', coalesce(s.sell, false), 'grace_h', s.grace_h,
                            'maint', coalesce(s.maint, false), 'maint_msg', coalesce(s.maint_msg, ''), 'v', 65);
end $function$;

-- ---------- 4. Thay px_my_renew ----------
CREATE OR REPLACE FUNCTION public.px_my_renew(p_id bigint, p_days integer, p_promo text DEFAULT NULL::text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; p px_proxies; unit_p bigint; o orders;
begin
  if auth.uid() is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into s from px_settings where id = 1;
  select * into p from px_proxies where id = p_id and user_id = auth.uid() for update;
  if p.id is null or p.status <> 'active' or p.expires_at <= now() - make_interval(hours => s.grace_h) then raise exception 'NOT_FOUND'; end if;
  if p.locked_at is not null then raise exception 'LOCKED'; end if;
  if p_days is null or p_days not between 1 and 365 then raise exception 'BAD_PLAN'; end if;
  unit_p := _px_price(s, p.kind, p.share, p_days);
  if unit_p is null then raise exception 'BAD_PLAN'; end if;
  if not _pc_rl('pxbuy:' || auth.uid()::text, 20, 3600) then raise exception 'SLOW_DOWN'; end if;
  o := _px_charge('Gia hạn ' || _px_name(p.kind, p.share) || ' (' || p.username || ')', p_days, unit_p, p_promo);
  update px_proxies set expires_at = greatest(expires_at, now()) + make_interval(days => p_days), price = price + unit_p where id = p.id returning * into p;
  update orders set status = 'done', items = 'Đã gia hạn proxy ' || p.username || ' tới ' || to_char(p.expires_at at time zone 'Asia/Ho_Chi_Minh', 'HH24:MI DD/MM/YYYY') where id = o.id and status = 'pending';
  return jsonb_build_object('ok', true, 'id', p.id, 'until', p.expires_at, 'order', o.id, 'total', o.total);
end $function$;

-- ---------- 5. Hàm mới ----------
CREATE OR REPLACE FUNCTION public.px_my_rot(p_id bigint, p_mode text, p_min integer DEFAULT NULL::integer, p_clean boolean DEFAULT true)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; p px_proxies; uid uuid := auth.uid(); m int; cl boolean;
begin
  if uid is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into s from px_settings where id = 1;
  select * into p from px_proxies where id = p_id and user_id = uid for update;
  if p.id is null or p.status <> 'active' or p.expires_at <= now() - make_interval(hours => s.grace_h) then raise exception 'NOT_FOUND'; end if;
  if p.locked_at is not null then raise exception 'LOCKED'; end if;
  if p.share <> 1 then raise exception 'SHARED'; end if;
  if p_mode is null or p_mode not in ('keep', 'auto', 'conn') or (p_mode = 'conn' and p.kind <> 'v6') then raise exception 'BAD_MODE'; end if;
  if p_mode = 'auto' and (p_min is null or p_min not between 5 and 1440) then raise exception 'BAD_MIN'; end if;
  if not _pc_rl('pxrot:' || uid::text, 30, 3600) then raise exception 'SLOW_DOWN'; end if;
  m := case when p_mode = 'auto' then p_min else null end;
  cl := coalesce(p_clean, true);
  update px_proxies set rot_mode = p_mode, rot_min = m, rot_clean = cl where id = p.id;
  return jsonb_build_object('ok', true, 'rot_mode', p_mode, 'rot_min', m, 'rot_clean', cl);
end $function$;
revoke all on function public.px_my_rot(bigint, text, integer, boolean) from public, anon;
grant execute on function public.px_my_rot(bigint, text, integer, boolean) to authenticated;

CREATE OR REPLACE FUNCTION public.px_admin_block(p_patch jsonb)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; blk jsonb; lk int; k text; elem jsonb; item text; arr text[];
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  if jsonb_typeof(p_patch) <> 'object' then raise exception 'BAD_PATCH'; end if;
  select * into s from px_settings where id = 1 for update;
  blk := coalesce(s.block, '{"on":true,"lock":5,"d":[],"w":[],"a":[]}'::jsonb);
  if p_patch ? 'on' then
    if jsonb_typeof(p_patch->'on') <> 'boolean' then raise exception 'BAD_PATCH'; end if;
    blk := jsonb_set(blk, '{on}', p_patch->'on', true);
  end if;
  if p_patch ? 'lock' then
    if jsonb_typeof(p_patch->'lock') <> 'number' then raise exception 'BAD_PATCH'; end if;
    if (p_patch->>'lock')::numeric < 0 or (p_patch->>'lock')::numeric > 100 then raise exception 'BAD_PATCH'; end if;
    lk := (p_patch->>'lock')::numeric::int;
    blk := jsonb_set(blk, '{lock}', to_jsonb(lk), true);
  end if;
  foreach k in array array['d', 'a'] loop
    if p_patch ? k then
      if jsonb_typeof(p_patch->k) <> 'array' or jsonb_array_length(p_patch->k) > 2000 then raise exception 'BAD_DOMAIN'; end if;
      arr := array[]::text[];
      for elem in select * from jsonb_array_elements(p_patch->k) loop
        if jsonb_typeof(elem) <> 'string' then raise exception 'BAD_DOMAIN'; end if;
        item := lower(btrim(elem #>> '{}'));
        if item !~ '^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$' then raise exception 'BAD_DOMAIN'; end if;
        if not (item = any(arr)) then arr := array_append(arr, item); end if;
      end loop;
      blk := jsonb_set(blk, array[k], to_jsonb(arr), true);
    end if;
  end loop;
  if p_patch ? 'w' then
    if jsonb_typeof(p_patch->'w') <> 'array' or jsonb_array_length(p_patch->'w') > 200 then raise exception 'BAD_WORD'; end if;
    arr := array[]::text[];
    for elem in select * from jsonb_array_elements(p_patch->'w') loop
      if jsonb_typeof(elem) <> 'string' then raise exception 'BAD_WORD'; end if;
      item := lower(btrim(elem #>> '{}'));
      if item !~ '^[a-z0-9-]{3,30}$' then raise exception 'BAD_WORD'; end if;
      if not (item = any(arr)) then arr := array_append(arr, item); end if;
    end loop;
    blk := jsonb_set(blk, '{w}', to_jsonb(arr), true);
  end if;
  update px_settings set block = blk, updated_at = now() where id = 1;
  return blk;
end $function$;
revoke all on function public.px_admin_block(jsonb) from public, anon;
grant execute on function public.px_admin_block(jsonb) to authenticated;

CREATE OR REPLACE FUNCTION public.px_admin_abuse()
 RETURNS jsonb
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s px_settings; items jsonb;
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  select * into s from px_settings where id = 1;
  select coalesce(jsonb_agg(r order by ord), '[]'::jsonb) into items from (
    select row_number() over (order by coalesce(p.locked_at, p.abuse_at) desc nulls last, p.id desc) ord,
           jsonb_build_object(
             'id', p.id,
             'user', coalesce(pr.username, '?'),
             'email', coalesce(pr.email, ''),
             'host', coalesce(h.name, '?'),
             'kind', p.kind,
             'unit', p.unit,
             'username', p.username,
             'hits', p.abuse_hits,
             'last', coalesce(p.abuse_last, ''),
             'at', p.abuse_at,
             'locked', (p.locked_at is not null),
             'locked_at', p.locked_at,
             'reason', coalesce(p.lock_reason, ''),
             'status', p.status
           ) r
      from px_proxies p left join profiles pr on pr.id = p.user_id left join vm_hosts h on h.id = p.host
     where p.abuse_hits > 0 or p.locked_at is not null
     order by coalesce(p.locked_at, p.abuse_at) desc nulls last, p.id desc
     limit 300
  ) q;
  return jsonb_build_object('block', coalesce(s.block, '{"on":true,"lock":5,"d":[],"w":[],"a":[]}'::jsonb), 'items', items);
end $function$;
revoke all on function public.px_admin_abuse() from public, anon;
grant execute on function public.px_admin_abuse() to authenticated;

CREATE OR REPLACE FUNCTION public.px_admin_lock(p_id bigint, p_lock boolean, p_reason text DEFAULT NULL::text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare p px_proxies;
begin
  if not is_admin() then raise exception 'NOT_ADMIN'; end if;
  if p_lock is null then raise exception 'BAD_PATCH'; end if;
  select * into p from px_proxies where id = p_id for update;
  if p.id is null then raise exception 'NOT_FOUND'; end if;
  if p_lock then
    update px_proxies
       set locked_at = now(),
           lock_reason = coalesce(nullif(left(btrim(coalesce(p_reason, '')), 200), ''), 'Admin khoá')
     where id = p.id;
  else
    update px_proxies
       set locked_at = null,
           lock_reason = null,
           abuse_hits = 0
     where id = p.id;
  end if;
  return jsonb_build_object('ok', true, 'id', p.id, 'locked', p_lock);
end $function$;
revoke all on function public.px_admin_lock(bigint, boolean, text) from public, anon;
grant execute on function public.px_admin_lock(bigint, boolean, text) to authenticated;

commit;

notify pgrst, 'reload schema';
