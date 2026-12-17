-- =====================================================================================================
-- CloudBlue v105 (17/12/2026) — #241 · #242 · #243 · KHOÁ QUYỀN THỪA TRONG CƠ SỞ DỮ LIỆU
--   Chỉ THU HỒI quyền mà web / app / máy chủ KHÔNG dùng tới. Không đổi dữ liệu, không đổi bảng, không đụng
--   tài khoản admin, không đổi logic hàm nào.
--
--   1) Bảng / view trong public: thu TRUNCATE · REFERENCES · TRIGGER của anon + authenticated
--      (RLS không chặn TRUNCATE; PostgREST không cần 3 quyền này) + mặc định cho bảng tạo sau này.
--   2) Hàm trigger (trả về trigger): thu EXECUTE của PUBLIC / anon / authenticated
--      (trigger vẫn chạy bình thường — Postgres không kiểm EXECUTE lúc trigger bắn).
--   3) Hàm admin_* mà khách CHƯA đăng nhập (anon) vẫn gọi được → chỉ còn authenticated + service_role
--      (bên trong hàm vẫn kiểm quyền admin như cũ).
--   4) View product_list: khẳng định chỉ ĐỌC (thu insert/update/delete nếu còn sót).
--
--   Chạy được nhiều lần (idempotent). Đã chạy thử trong giao dịch rollback trước khi chạy thật.
-- =====================================================================================================

-- 1) Bảng / view / bảng ngoài
do $v105_tbl$
declare t record;
begin
  for t in
    select c.relname
      from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public' and c.relkind in ('r', 'p', 'v', 'm', 'f')
  loop
    execute format('revoke truncate, references, trigger on table public.%I from anon, authenticated', t.relname);
  end loop;
end $v105_tbl$;

alter default privileges for role postgres in schema public
  revoke truncate, references, trigger on tables from anon, authenticated;

-- 4) View danh mục sản phẩm: chỉ đọc
revoke insert, update, delete on public.product_list from anon, authenticated;

-- 2) Hàm trigger
do $v105_trg$
declare f record;
begin
  for f in
    select p.oid::regprocedure as sig
      from pg_proc p join pg_namespace n on n.oid = p.pronamespace
     where n.nspname = 'public' and p.prorettype = 'trigger'::regtype
  loop
    execute format('revoke execute on function %s from public, anon, authenticated', f.sig);
  end loop;
end $v105_trg$;

-- 3) Hàm admin_* khách vô danh còn gọi được
do $v105_adm$
declare f record; had_auth boolean;
begin
  for f in
    select p.oid, p.oid::regprocedure as sig
      from pg_proc p join pg_namespace n on n.oid = p.pronamespace
     where n.nspname = 'public' and p.proname like 'admin\_%'
       and has_function_privilege('anon', p.oid, 'execute')
  loop
    had_auth := has_function_privilege('authenticated', f.oid, 'execute');
    execute format('revoke execute on function %s from public, anon', f.sig);
    execute format('grant execute on function %s to service_role', f.sig);
    if had_auth then
      execute format('grant execute on function %s to authenticated', f.sig);
    end if;
  end loop;
end $v105_adm$;

update public.settings
   set data = coalesce(data, '{}'::jsonb) || jsonb_build_object('db_harden_v', 105)
 where id = 1;

-- Kiểm sau khi chạy (phải ra: 0 · [] · [] · true)
select
  (select count(*) from information_schema.role_table_grants
    where table_schema = 'public' and grantee in ('anon', 'authenticated')
      and privilege_type in ('TRUNCATE', 'REFERENCES', 'TRIGGER'))                         as thua_quyen_bang,
  (select coalesce(jsonb_agg(p.proname), '[]'::jsonb) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public' and p.prorettype = 'trigger'::regtype
      and (has_function_privilege('anon', p.oid, 'execute') or has_function_privilege('authenticated', p.oid, 'execute'))) as trigger_con_goi_duoc,
  (select coalesce(jsonb_agg(p.proname), '[]'::jsonb) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public' and p.proname like 'admin\_%' and has_function_privilege('anon', p.oid, 'execute')) as admin_khach_goi_duoc,
  (select bool_and(has_function_privilege('authenticated', p.oid, 'execute')) from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'public' and p.proname in ('admin_add_stock2', 'admin_stock_guard'))  as admin_van_dung_duoc;
