-- =====================================================================================================
-- CloudBlue v106 (17/12/2026) — #245 + #241 · MÁY THẬT: ĐĂNG KÝ MÃ GSF GOOGLE PLAY & BẢO MẬT
--   Chỉ phần Máy thật (Cloud Real). Không đụng Cloud Phone, không đổi cột bảng real_devices.
--   Chạy lại nhiều lần an toàn (idempotent).
--
--   1. Bảng public.real_gsf_reg(gsf, reg, at, by):
--      - Đánh dấu theo chính mã GSF (khi mã GSF đổi sẽ tự hiện "chưa đăng ký").
--      - Bật RLS, KHÔNG policy; thu hồi toàn bộ quyền của public, anon, authenticated.
--   2. Hàm admin_real_gsf_list() → jsonb mảng {gsf, reg, at}.
--   3. Hàm admin_real_gsf_mark(p_gsf text, p_reg boolean) → upsert / xoá.
--      - Cả hai: security definer set search_path = public; kiểm public.is_admin() ở đầu hàm;
--        revoke execute from public, anon; grant execute to authenticated.
--   4. Ghi settings.data.real_gsf_v = 106 + reload PostgREST schema.
-- =====================================================================================================

-- 1. Bảng theo dõi mã GSF đã đăng ký trên google.com/android/uncertified
create table if not exists public.real_gsf_reg (
  gsf text primary key check (gsf ~ '^[0-9]{6,25}$'),
  reg boolean not null default true,
  at  timestamptz default now(),
  by  uuid
);

alter table public.real_gsf_reg enable row level security;
revoke all on table public.real_gsf_reg from public, anon, authenticated;

-- 2. Danh sách mã GSF đã đăng ký (chỉ admin)
create or replace function public.admin_real_gsf_list()
returns jsonb
language plpgsql
stable
security definer
set search_path = public
as $function$
-- v106 (17/12/2026)
begin
  if not public.is_admin() then
    raise exception 'NOT_ADMIN';
  end if;
  return coalesce((
    select jsonb_agg(
      jsonb_build_object('gsf', r.gsf, 'reg', r.reg, 'at', r.at)
      order by r.at desc, r.gsf
    )
    from public.real_gsf_reg r
  ), '[]'::jsonb);
end $function$;

revoke execute on function public.admin_real_gsf_list() from public, anon;
grant execute on function public.admin_real_gsf_list() to authenticated;

-- 3. Đánh dấu / bỏ đánh dấu mã GSF đã đăng ký (chỉ admin)
create or replace function public.admin_real_gsf_mark(
  p_gsf text,
  p_reg boolean default true
)
returns jsonb
language plpgsql
security definer
set search_path = public
as $function$
-- v106 (17/12/2026)
declare
  v_gsf text;
  v_at  timestamptz;
begin
  if not public.is_admin() then
    raise exception 'NOT_ADMIN';
  end if;
  v_gsf := btrim(coalesce(p_gsf, ''));
  if v_gsf !~ '^[0-9]{6,25}$' then
    raise exception 'INVALID_GSF';
  end if;
  if coalesce(p_reg, true) then
    insert into public.real_gsf_reg (gsf, reg, at, by)
    values (v_gsf, true, now(), auth.uid())
    on conflict (gsf) do update
      set reg = true, at = now(), by = auth.uid()
    returning at into v_at;
    return jsonb_build_object('ok', true, 'gsf', v_gsf, 'reg', true, 'at', v_at);
  else
    delete from public.real_gsf_reg where gsf = v_gsf;
    return jsonb_build_object('ok', true, 'gsf', v_gsf, 'reg', false, 'at', null);
  end if;
end $function$;

revoke execute on function public.admin_real_gsf_mark(text, boolean) from public, anon;
grant execute on function public.admin_real_gsf_mark(text, boolean) to authenticated;

-- 4. Đánh dấu phiên bản v106 trong settings.data
update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('real_gsf_v', 106)
 where id = 1;

notify pgrst, 'reload schema';
