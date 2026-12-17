-- =====================================================================================================
-- CloudBlue v103 — 🧧 Lì xì Tết may mắn (#238)
--   Chạy trên Supabase SQL Editor (chạy lại nhiều lần không lỗi).
--   Dùng lại sẵn có trên prod: _wheel_rand(bigint), _promo_gen_code(int), _promo_norm(text),
--   is_admin(), bảng promo_codes, topups, profiles.
-- =====================================================================================================

-- 1. Bảng cấu hình lì xì (1 dòng duy nhất id = 1)
create table if not exists public.tet_lixi_cfg (
  id          int primary key default 1 check (id = 1),
  "on"        boolean not null default false,
  season      text not null default '2027',
  starts_at   timestamptz null,
  ends_at     timestamptz null,
  days        int not null default 7 check (days between 1 and 60),
  max_vnd     bigint not null default 0 check (max_vnd >= 0),
  scopes      text[] not null default '{cp_new,cp_renew,cp_upgrade,vps_new,vps_renew}',
  need_topup  bigint not null default 0 check (need_topup >= 0),
  prizes      jsonb not null default '[{"pct":40,"rate":5},{"pct":35,"rate":10},{"pct":30,"rate":15},{"pct":25,"rate":20},{"pct":20,"rate":25}]'::jsonb,
  updated_at  timestamptz not null default now()
);

insert into public.tet_lixi_cfg(id) values (1) on conflict (id) do nothing;

-- 2. Bảng lịch sử mở lì xì (mỗi tài khoản 1 lần / mùa)
create table if not exists public.tet_lixi_open (
  user_id     uuid not null references public.profiles(id) on delete cascade,
  season      text not null,
  slot        int not null check (slot between 1 and 6),
  prize_idx   int null,
  pct         int null,
  code_id     uuid null,
  code        text null,
  created_at  timestamptz not null default now(),
  primary key (user_id, season)
);

create index if not exists tet_lixi_open_season_at_idx
  on public.tet_lixi_open(season, created_at desc);

-- Bật RLS, KHÔNG tạo policy — chỉ truy cập qua các hàm SECURITY DEFINER
alter table public.tet_lixi_cfg  enable row level security;
alter table public.tet_lixi_open enable row level security;

revoke all on public.tet_lixi_cfg  from public, anon, authenticated;
revoke all on public.tet_lixi_open from public, anon, authenticated;

-- 3. Trạng thái lì xì cho khách (anon + authenticated) — KHÔNG trả bảng giải hay mã chủ shop nhập
create or replace function public.tet_lixi_status()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $$
declare
  v_cfg   public.tet_lixi_cfg;
  v_uid   uuid := auth.uid();
  v_on    boolean := false;
  v_lo    int;
  v_hi    int;
  v_open  public.tet_lixi_open;
  v_found boolean := false;
  v_exp   timestamptz;
  v_used  boolean := false;
begin
  select * into v_cfg from public.tet_lixi_cfg where id = 1;
  if not found then
    return jsonb_build_object('on', false, 'slots', 6, 'lo', 20, 'hi', 40, 'need_topup', 0, 'opened', false, 'result', null);
  end if;

  v_on := coalesce(v_cfg."on", false)
      and (v_cfg.starts_at is null or now() >= v_cfg.starts_at)
      and (v_cfg.ends_at   is null or now() <= v_cfg.ends_at);

  select min((x->>'pct')::int), max((x->>'pct')::int)
    into v_lo, v_hi
    from jsonb_array_elements(coalesce(v_cfg.prizes, '[]'::jsonb)) x
   where coalesce((x->>'rate')::numeric, 0) > 0
     and (x->>'pct') ~ '^\d+$';

  if v_lo is null then
    select min((x->>'pct')::int), max((x->>'pct')::int)
      into v_lo, v_hi
      from jsonb_array_elements(coalesce(v_cfg.prizes, '[]'::jsonb)) x
     where (x->>'pct') ~ '^\d+$';
  end if;

  if v_uid is not null then
    select * into v_open
      from public.tet_lixi_open
     where user_id = v_uid and season = v_cfg.season;
    v_found := found;
    if v_found and v_open.code_id is not null then
      select pc.expires_at, (coalesce(pc.used, 0) > 0)
        into v_exp, v_used
        from public.promo_codes pc
       where pc.id = v_open.code_id;
    end if;
  end if;

  return jsonb_build_object(
    'on', v_on,
    'season', v_cfg.season,
    'slots', 6,
    'lo', coalesce(v_lo, 20),
    'hi', coalesce(v_hi, 40),
    'need_topup', coalesce(v_cfg.need_topup, 0),
    'opened', v_found,
    'result', case when v_found then jsonb_build_object(
      'slot', v_open.slot,
      'pct', v_open.pct,
      'code', v_open.code,
      'expires_at', v_exp,
      'used', coalesce(v_used, false),
      'none', (v_open.code is null)
    ) else null end
  );
end;
$$;

revoke all on function public.tet_lixi_status() from public;
grant execute on function public.tet_lixi_status() to anon, authenticated;

-- 4. Mở 1 bao lì xì (authenticated) — khoá giao dịch, mỗi tài khoản 1 lần / mùa
create or replace function public.tet_lixi_open(p_slot int)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_uid     uuid := auth.uid();
  v_cfg     public.tet_lixi_cfg;
  v_open    public.tet_lixi_open;
  v_topup   bigint := 0;
  v_roll    bigint;
  v_acc     bigint := 0;
  v_item    jsonb;
  v_idx     int := 0;
  v_hit_idx int := null;
  v_pct     int := null;
  v_preset  text := null;
  v_code_id uuid := null;
  v_code    text := null;
  v_exp     timestamptz := null;
  v_try     int;
  v_cand    text;
begin
  if v_uid is null then
    raise exception 'NEED_LOGIN';
  end if;

  if p_slot is null or p_slot < 1 or p_slot > 6 then
    raise exception 'BAD_SLOT';
  end if;

  select * into v_cfg from public.tet_lixi_cfg where id = 1;
  if not found
     or not coalesce(v_cfg."on", false)
     or (v_cfg.starts_at is not null and now() < v_cfg.starts_at)
     or (v_cfg.ends_at   is not null and now() > v_cfg.ends_at) then
    raise exception 'LIXI_OFF';
  end if;

  -- Khoá chống bấm đúp nhiều tab cùng lúc
  perform pg_advisory_xact_lock(hashtext('lixi:' || v_uid::text));

  -- Đã mở mùa này → trả lại kết quả cũ, không bốc lại
  select * into v_open
    from public.tet_lixi_open
   where user_id = v_uid and season = v_cfg.season;
  if found then
    if v_open.code_id is not null then
      select expires_at into v_exp from public.promo_codes where id = v_open.code_id;
    end if;
    return jsonb_build_object(
      'ok', true,
      'slot', v_open.slot,
      'pct', v_open.pct,
      'code', v_open.code,
      'expires_at', v_exp,
      'none', (v_open.code is null)
    );
  end if;

  -- Kiểm tra điều kiện tổng nạp tối thiểu (nếu có)
  if coalesce(v_cfg.need_topup, 0) > 0 then
    select coalesce(sum(amount), 0)
      into v_topup
      from public.topups
     where user_id = v_uid and status = 'done';
    if v_topup < v_cfg.need_topup then
      raise exception 'NEED_TOPUP';
    end if;
  end if;

  -- Bốc ngẫu nhiên chính xác tới 0.01% (thang 10000) bằng _wheel_rand
  v_roll := public._wheel_rand(10000);
  for v_item in select value from jsonb_array_elements(coalesce(v_cfg.prizes, '[]'::jsonb))
  loop
    v_acc := v_acc + round(greatest(0, coalesce((v_item->>'rate')::numeric, 0)) * 100)::bigint;
    if v_roll < v_acc then
      v_hit_idx := v_idx;
      v_pct := (v_item->>'pct')::int;
      v_preset := nullif(trim(coalesce(v_item->>'code', '')), '');
      exit;
    end if;
    v_idx := v_idx + 1;
  end loop;

  if v_hit_idx is not null and v_pct is not null then
    if v_preset is not null then
      -- Dùng đúng mã chủ shop đã tạo sẵn (còn active + kind discount)
      select pc.id, pc.code, pc.expires_at, coalesce(pc.d_percent, v_pct)
        into v_code_id, v_code, v_exp, v_pct
        from public.promo_codes pc
       where public._promo_norm(pc.code) = public._promo_norm(v_preset)
         and pc.active = true
         and pc.kind = 'discount'
         and pc.archived_at is null
         and pc.holder_id is null
         and (pc.max_uses is null or pc.used < pc.max_uses)
         and (pc.starts_at is null or pc.starts_at <= now())
         and (pc.expires_at is null or pc.expires_at > now())
       limit 1;
    end if;

    -- Nếu không có mã tạo sẵn (hoặc mã sẵn đã hết hạn) → tự tạo mã riêng cho khách
    if v_code is null then
      v_exp := now() + make_interval(days => greatest(1, least(60, coalesce(v_cfg.days, 7))));
      for v_try in 1..8 loop
        v_cand := 'TET' || v_pct::text || upper(public._promo_gen_code(8));
        begin
          insert into public.promo_codes(
            code, kind, note, d_percent, d_max, d_min_order, scopes,
            max_uses, per_user, expires_at, active, owner_id, holder_id, source
          )
          values (
            v_cand,
            'discount',
            'Lì xì Tết ' || v_cfg.season || ' · ' || v_pct::text || '%',
            v_pct,
            nullif(coalesce(v_cfg.max_vnd, 0), 0),
            0,
            v_cfg.scopes,
            1,
            1,
            v_exp,
            true,
            v_uid,
            v_uid,
            'lixi'
          )
          returning id, code into v_code_id, v_code;
          exit;
        exception when unique_violation then
          -- trùng mã ngẫu nhiên → thử sinh lại
        end;
      end loop;
    end if;
  end if;

  insert into public.tet_lixi_open(user_id, season, slot, prize_idx, pct, code_id, code)
  values (v_uid, v_cfg.season, p_slot, v_hit_idx, case when v_code is not null then v_pct else null end, v_code_id, v_code);

  return jsonb_build_object(
    'ok', true,
    'slot', p_slot,
    'pct', case when v_code is not null then v_pct else null end,
    'code', v_code,
    'expires_at', v_exp,
    'none', (v_code is null)
  );
end;
$$;

revoke all on function public.tet_lixi_open(int) from public, anon;
grant execute on function public.tet_lixi_open(int) to authenticated;

-- 5. Admin: lấy cấu hình đầy đủ + thống kê + 200 lượt mở gần nhất
create or replace function public.admin_tet_lixi_get()
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_cfg    public.tet_lixi_cfg;
  v_stats  jsonb;
  v_bypct  jsonb;
  v_recent jsonb;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  select * into v_cfg from public.tet_lixi_cfg where id = 1;

  select coalesce(jsonb_agg(jsonb_build_object('pct', pct, 'won', won, 'used', used) order by pct desc), '[]'::jsonb)
    into v_bypct
    from (
      select o.pct,
             count(*)::int as won,
             count(*) filter (where coalesce(pc.used, 0) > 0)::int as used
        from public.tet_lixi_open o
        left join public.promo_codes pc on pc.id = o.code_id
       where o.season = v_cfg.season and o.code is not null
       group by o.pct
    ) s;

  select jsonb_build_object(
    'total', count(*)::int,
    'won', count(*) filter (where o.code is not null)::int,
    'lost', count(*) filter (where o.code is null)::int,
    'used', count(*) filter (where o.code is not null and coalesce(pc.used, 0) > 0)::int,
    'by_pct', v_bypct
  )
    into v_stats
    from public.tet_lixi_open o
    left join public.promo_codes pc on pc.id = o.code_id
   where o.season = v_cfg.season;

  select coalesce(jsonb_agg(row_to_json(r)::jsonb), '[]'::jsonb)
    into v_recent
    from (
      select coalesce(p.username, left(o.user_id::text, 8)) as username,
             o.season,
             o.slot,
             o.pct,
             o.code,
             coalesce(pc.used, 0) > 0 as used,
             o.created_at
        from public.tet_lixi_open o
        left join public.profiles p on p.id = o.user_id
        left join public.promo_codes pc on pc.id = o.code_id
       where o.season = v_cfg.season
       order by o.created_at desc
       limit 200
    ) r;

  return jsonb_build_object(
    'cfg', jsonb_build_object(
      'on', v_cfg."on",
      'season', v_cfg.season,
      'starts_at', v_cfg.starts_at,
      'ends_at', v_cfg.ends_at,
      'days', v_cfg.days,
      'max_vnd', v_cfg.max_vnd,
      'scopes', v_cfg.scopes,
      'need_topup', v_cfg.need_topup,
      'prizes', v_cfg.prizes,
      'updated_at', v_cfg.updated_at
    ),
    'stats', v_stats,
    'recent', v_recent
  );
end;
$$;

revoke all on function public.admin_tet_lixi_get() from public, anon;
grant execute on function public.admin_tet_lixi_get() to authenticated;

-- 6. Admin: lưu cấu hình lì xì (kiểm chặt pct, rate, scopes, mã tạo sẵn)
create or replace function public.admin_tet_lixi_save(p_cfg jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_on       boolean;
  v_starts   timestamptz;
  v_ends     timestamptz;
  v_days     int;
  v_max_vnd  bigint;
  v_need_top bigint;
  v_scopes   text[];
  v_allowed  constant text[] := array['cp_new','cp_renew','cp_upgrade','vps_new','vps_renew','product'];
  v_prizes   jsonb;
  v_clean    jsonb := '[]'::jsonb;
  v_item     jsonb;
  v_pct      int;
  v_rate     numeric;
  v_sum      numeric := 0;
  v_code     text;
  v_ok_code  boolean;
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;

  if p_cfg is null or jsonb_typeof(p_cfg) <> 'object' then
    raise exception 'BAD_CFG';
  end if;

  v_on := coalesce((p_cfg->>'on')::boolean, false);
  v_starts := nullif(trim(coalesce(p_cfg->>'starts_at', '')), '')::timestamptz;
  v_ends   := nullif(trim(coalesce(p_cfg->>'ends_at', '')), '')::timestamptz;
  v_days   := coalesce((p_cfg->>'days')::int, 7);
  v_max_vnd  := coalesce((p_cfg->>'max_vnd')::bigint, 0);
  v_need_top := coalesce((p_cfg->>'need_topup')::bigint, 0);

  if v_days < 1 or v_days > 60 then
    raise exception 'BAD_DAYS';
  end if;
  if v_max_vnd < 0 or v_need_top < 0 then
    raise exception 'BAD_AMOUNT';
  end if;
  if v_starts is not null and v_ends is not null and v_ends < v_starts then
    raise exception 'BAD_TIME_RANGE';
  end if;

  select coalesce(array_agg(distinct s), '{}')
    into v_scopes
    from jsonb_array_elements_text(coalesce(p_cfg->'scopes', '[]'::jsonb)) s;
  if coalesce(array_length(v_scopes, 1), 0) = 0 or not (v_scopes <@ v_allowed) then
    raise exception 'BAD_SCOPES';
  end if;

  v_prizes := coalesce(p_cfg->'prizes', '[]'::jsonb);
  if jsonb_typeof(v_prizes) <> 'array' or jsonb_array_length(v_prizes) < 1 or jsonb_array_length(v_prizes) > 12 then
    raise exception 'BAD_PRIZES';
  end if;

  for v_item in select value from jsonb_array_elements(v_prizes)
  loop
    v_pct  := (v_item->>'pct')::int;
    v_rate := (v_item->>'rate')::numeric;
    v_code := nullif(trim(coalesce(v_item->>'code', '')), '');

    if v_pct is null or v_pct < 1 or v_pct > 90 then
      raise exception 'BAD_PCT';
    end if;
    if v_rate is null or v_rate < 0 or v_rate > 100 then
      raise exception 'BAD_RATE';
    end if;
    v_sum := v_sum + v_rate;

    if v_code is not null then
      select exists (
        select 1 from public.promo_codes pc
         where public._promo_norm(pc.code) = public._promo_norm(v_code)
           and pc.active = true
           and pc.kind = 'discount'
           and pc.archived_at is null
           and pc.holder_id is null
      ) into v_ok_code;
      if not v_ok_code then
        raise exception 'LIXI_BAD_CODE:%', v_code;
      end if;
      v_clean := v_clean || jsonb_build_array(jsonb_build_object('pct', v_pct, 'rate', v_rate, 'code', upper(v_code)));
    else
      v_clean := v_clean || jsonb_build_array(jsonb_build_object('pct', v_pct, 'rate', v_rate));
    end if;
  end loop;

  if v_sum > 100 then
    raise exception 'BAD_RATE_SUM';
  end if;

  update public.tet_lixi_cfg
     set "on"       = v_on,
         starts_at  = v_starts,
         ends_at    = v_ends,
         days       = v_days,
         max_vnd    = v_max_vnd,
         scopes     = v_scopes,
         need_topup = v_need_top,
         prizes     = v_clean,
         updated_at = now()
   where id = 1;

  -- Ghi cờ bật/tắt ra settings để web chỉ gọi tet_lixi_status khi lì xì đang bật
  update public.settings
     set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('tet_lixi_on', v_on)
   where id = 1;

  return public.admin_tet_lixi_get();
end;
$$;

revoke all on function public.admin_tet_lixi_save(jsonb) from public, anon;
grant execute on function public.admin_tet_lixi_save(jsonb) to authenticated;

-- 7. Admin: đổi mùa mới → mọi khách mở lại được (giữ nguyên lịch sử mùa cũ)
create or replace function public.admin_tet_lixi_reset(p_season text)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_season text := trim(coalesce(p_season, ''));
begin
  if not public.is_admin() then
    raise exception 'FORBIDDEN';
  end if;
  if length(v_season) < 1 or length(v_season) > 32 then
    raise exception 'BAD_SEASON';
  end if;

  update public.tet_lixi_cfg
     set season = v_season,
         updated_at = now()
   where id = 1;

  return public.admin_tet_lixi_get();
end;
$$;

revoke all on function public.admin_tet_lixi_reset(text) from public, anon;
grant execute on function public.admin_tet_lixi_reset(text) to authenticated;

-- Ghi dấu phiên bản v103 vào settings.data
update public.settings
   set data = jsonb_set(coalesce(data, '{}'::jsonb), '{tet_lixi_v}', '103'::jsonb, true)
 where id = 1;

notify pgrst, 'reload schema';
