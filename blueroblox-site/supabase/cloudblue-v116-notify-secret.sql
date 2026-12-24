-- =====================================================================================================
-- CloudBlue v116 (25/12/2026) — MÃ BÍ MẬT KÝ TIN BÁO CỦA MÁY THEO DÕI
-- -----------------------------------------------------------------------------------------------------
-- Máy theo dõi CH Play ký tin báo gửi /api/notify-admin bằng HMAC-SHA256. Khoá dịch vụ Supabase trên máy
-- (kiểu sb_secret_…) khác khoá web đang dùng (SUPABASE_SERVICE_ROLE_KEY) nên chữ ký không khớp.
-- Bảng 1 dòng giữ 1 mã bí mật ngẫu nhiên — chỉ khoá dịch vụ đọc được (RLS bật, không chính sách, thu quyền
-- anon / authenticated). Web và máy theo dõi cùng đọc mã này để ký / kiểm chữ ký.
-- Chạy lại nhiều lần an toàn: không đổi mã đã có.
-- =====================================================================================================

begin;

create table if not exists public.notify_secret (
  id         smallint    primary key default 1 check (id = 1),
  secret     text        not null default replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', ''),
  created_at timestamptz not null default now()
);

alter table public.notify_secret enable row level security;
revoke all on table public.notify_secret from public, anon, authenticated;
grant select on table public.notify_secret to service_role;

insert into public.notify_secret (id) values (1) on conflict (id) do nothing;

commit;
notify pgrst, 'reload schema';
