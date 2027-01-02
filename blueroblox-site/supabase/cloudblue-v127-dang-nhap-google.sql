-- =====================================================================================================
-- CloudBlue v127 (02/01/2027 · #169 + #178) — TIẾP TỤC VỚI GOOGLE + CHẶN TẠO TÀI KHOẢN HÀNG LOẠT
--   Chạy trong Supabase SQL Editor, chạy lại nhiều lần cũng được. Danh sách mail dùng một lần nằm ở tệp
--   cloudblue-v127-mail-rac.sql (chạy sau tệp này).
--   Chạy xong mới bật trong Authentication:
--     Providers › Google (chỉ cần Client ID) · Hooks › Before User Created = public.hook_before_user_created · Manual linking.
--   TẮT KHẨN:  tắt chặn hàng loạt → update signup_guard_cfg set bat = false;
--              tạm dừng nhận tài khoản mới → update signup_guard_cfg set tam_dung = true;
--              ẩn nút Google → settings.data.google_login = false
-- =====================================================================================================

-- ---------- 1. Bảng (không ai đọc được từ web: bật RLS, không có policy, thu quyền) ----------
create table if not exists public.mail_rac (ten text primary key);                        -- đuôi mail dùng một lần
create table if not exists public.mail_sai (ten text primary key, dung text not null);    -- đuôi mail gõ nhầm → đuôi đúng
create table if not exists public.signup_guard_cfg (
  id int primary key default 1 check (id = 1),
  bat boolean not null default true,                 -- false = không chặn theo số lượng / mail rác (vẫn ghi nhật ký)
  tam_dung boolean not null default false,           -- true = tạm dừng nhận tài khoản mới
  mk_10p int not null default 4,  mk_1g int not null default 6,   mk_1n int not null default 12,    -- 1 mạng, đăng ký bằng mật khẩu: 10 phút / 1 giờ / 1 ngày
  gg_10p int not null default 8,  gg_1g int not null default 15,  gg_1n int not null default 40,    -- 1 mạng, bằng Google
  ca_mk_10p int not null default 40, ca_mk_1g int not null default 150, ca_gg_10p int not null default 150,  -- cả shop
  mang_tha text[] not null default '{}',             -- mạng được miễn đếm
  mail_tha text[] not null default '{}'              -- mail của chính shop (được phép có chữ CloudBlue)
);
insert into public.signup_guard_cfg(id) values (1) on conflict do nothing;
create table if not exists public.signup_log (
  id bigint generated always as identity primary key, luc timestamptz not null default now(),
  cach text not null, mang text, duoi text, kq text not null);                            -- cach: mk | gg · kq: ok hoặc mã từ chối
create index if not exists signup_log_luc on public.signup_log (luc);
create table if not exists public.google_links (
  user_id uuid primary key references auth.users(id) on delete cascade,
  mail text, can_hoi boolean not null default false, mk_cu text,                          -- mk_cu = dấu vân của mật khẩu lúc nối (để biết đã đổi thật)
  luc timestamptz not null default now(), xong_luc timestamptz);
create table if not exists public.google_link_cho (
  user_id uuid primary key references auth.users(id) on delete cascade, het_han timestamptz not null);
create table if not exists public.app_vao (
  ma_bam text primary key, khoa text not null, rt text not null, app text not null,
  user_id uuid not null references auth.users(id) on delete cascade, het_han timestamptz not null);

do $$ declare t text; begin
  foreach t in array array['mail_rac','mail_sai','signup_guard_cfg','signup_log','google_links','google_link_cho','app_vao'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
  end loop;
end $$;

insert into public.mail_sai(ten, dung) values
  ('gmail.con','gmail.com'),('gmail.cm','gmail.com'),('gmail.om','gmail.com'),('gmail.cim','gmail.com'),('gmail.comm','gmail.com'),
  ('gmail.coom','gmail.com'),('gmail.vom','gmail.com'),('gmail.xom','gmail.com'),('gmail.coim','gmail.com'),('gmail.cpm','gmail.com'),
  ('gmail.com.vn','gmail.com'),('gmail.vn','gmail.com'),('gmail.co','gmail.com'),('gmail','gmail.com'),
  ('gamil.com','gmail.com'),('gamil.con','gmail.com'),('gmai.com','gmail.com'),('gmai.con','gmail.com'),('gmial.com','gmail.com'),
  ('gmil.com','gmail.com'),('gmal.com','gmail.com'),('gmaill.com','gmail.com'),('gmaii.com','gmail.com'),('gmaul.com','gmail.com'),
  ('gmali.com','gmail.com'),('gnail.com','gmail.com'),('ggmail.com','gmail.com'),('gmaik.com','gmail.com'),('gmqil.com','gmail.com'),
  ('gmsil.com','gmail.com'),('gimail.com','gmail.com'),('gemail.com','gmail.com'),('gmeil.com','gmail.com'),('gmaio.com','gmail.com'),
  ('hotmail.con','hotmail.com'),('hotmial.com','hotmail.com'),('hotmai.com','hotmail.com'),('hotnail.com','hotmail.com'),
  ('yahoo.con','yahoo.com'),('yaho.com','yahoo.com'),('yahooo.com','yahoo.com'),('yahoo.cm','yahoo.com'),
  ('outlook.con','outlook.com'),('outlok.com','outlook.com'),('outloo.com','outlook.com'),
  ('icloud.con','icloud.com'),('iclould.com','icloud.com'),('icoud.com','icloud.com'),('icloud.cm','icloud.com')
on conflict (ten) do update set dung = excluded.dung;

-- ---------- 2. Hàm phụ ----------
-- Cùng 1 hộp thư = cùng 1 khoá: Gmail bỏ dấu chấm, bỏ phần +xxx, googlemail = gmail.
create or replace function public.mail_key(p text) returns text
language sql immutable parallel safe set search_path = '' as $$
  select case when position('@' in coalesce(p, '')) = 0 then null
    when x.d in ('gmail.com', 'googlemail.com') then replace(x.l, '.', '') || '@gmail.com'
    else x.l || '@' || x.d end
  from (select split_part(split_part(lower(btrim(coalesce(p, ''))), '@', 1), '+', 1) as l, split_part(lower(btrim(coalesce(p, ''))), '@', 2) as d) x
$$;
create index if not exists profiles_mail_key_idx on public.profiles (public.mail_key(email));

-- Mạng của khách: IPv4 giữ nguyên, IPv6 gộp theo /64 (1 thuê bao có rất nhiều địa chỉ trong cùng /64).
create or replace function public._mang(p_ip text) returns text
language plpgsql immutable set search_path = '' as $$
declare a inet;
begin
  if coalesce(btrim(p_ip), '') = '' then return null; end if;
  a := btrim(p_ip)::inet;
  if family(a) = 6 then return host(network(set_masklen(a, 64))) || '/64'; end if;
  return host(a);
exception when others then return null;
end $$;

-- Đuôi mail có phải loại dùng một lần không (kể cả tên miền con).
create or replace function public._mail_rac(p_duoi text) returns boolean
language plpgsql stable security definer set search_path = '' as $$
declare d text := lower(btrim(coalesce(p_duoi, '')));
begin
  while position('.' in d) > 0 loop
    if exists (select 1 from public.mail_rac r where r.ten = d) then return true; end if;
    d := substr(d, position('.' in d) + 1);
  end loop;
  return false;
end $$;

-- Tên đăng nhập cho tài khoản tạo bằng Google: lấy TÊN GỌI (không lấy họ tên đầy đủ, không lấy mail) + số ngẫu nhiên.
create or replace function public._ten_tu_google(p_ten text, p_id uuid) returns text
language plpgsql volatile security definer set search_path = 'public' as $$
declare s text; t text; i int; u text; dp text := 'user_' || substr(replace(p_id::text, '-', ''), 1, 8);
begin
  s := translate(normalize(coalesce(p_ten, ''), NFC),
    'àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ',
    'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyydAAAAAAAAAAAAAAAAAEEEEEEEEEEEIIIIIOOOOOOOOOOOOOOOOOUUUUUUUUUUUYYYYYD');
  t := (regexp_match(btrim(s), '([^[:space:]]+)$'))[1];
  t := left(initcap(lower(regexp_replace(coalesce(t, ''), '[^A-Za-z]', '', 'g'))), 14);
  if length(t) < 2 then return dp; end if;
  for i in 1..12 loop
    u := t || (1000 + floor(random() * case when i < 6 then 9000 else 99000 end))::int::text;
    if _name_blocked(u, null) is null and not exists (select 1 from profiles where lower(username) = lower(u)) then return u; end if;
  end loop;
  return dp;
end $$;

create or replace function public._tu_choi(p_ma text, p_cau text, p_them text default null) returns jsonb
language sql immutable set search_path = '' as $$
  select jsonb_build_object('error', jsonb_build_object('http_code', 403, 'message', p_cau || ' [' || p_ma || coalesce(':' || p_them, '') || ']'))
$$;

-- ---------- 3. Chặn ở cửa: chạy TRƯỚC khi Supabase tạo bất kỳ tài khoản nào (mật khẩu hoặc Google) ----------
create or replace function public.hook_before_user_created(event jsonb) returns jsonb
language plpgsql volatile security definer set search_path = 'public' as $$
declare
  c signup_guard_cfg;
  u jsonb := coalesce(event -> 'user', '{}'::jsonb);
  em text := lower(btrim(coalesce(u ->> 'email', '')));
  gg boolean := lower(coalesce(u -> 'app_metadata' ->> 'provider', 'email')) = 'google';
  k text := case when gg then 'gg' else 'mk' end;
  dm text := split_part(em, '@', 2);
  m text := _mang(event -> 'metadata' ->> 'ip_address');
  tra jsonb; ma text; v text; n10 int; n1g int; n1n int;
begin
  begin
    select * into c from signup_guard_cfg where id = 1;
    if em = any (coalesce(c.mail_tha, '{}')) then ma := 'ok';                                          -- mail của chính shop
    elsif coalesce(c.tam_dung, false) then
      ma := 'TAM_DUNG'; tra := _tu_choi(ma, 'Shop đang tạm dừng nhận tài khoản mới. Thử lại sau nhé.');
    elsif _name_blocked(case when gg then null else u -> 'user_metadata' ->> 'username' end, em) is not null then
      ma := 'TEN_CAM'; tra := _tu_choi(ma, 'Tên hoặc mail này giống tên của shop nên không dùng được.');
    else
      -- cùng hộp thư đã có tài khoản (Gmail thêm dấu chấm / +xxx). Trùng y nguyên thì Supabase tự xử lý.
      select p.email into v from profiles p where mail_key(p.email) = mail_key(em) and lower(p.email) <> em limit 1;
      if v is not null then
        ma := 'MAIL_TRUNG';
        tra := _tu_choi(ma, 'Hộp thư này đã có tài khoản. Hãy đăng nhập hoặc bấm Quên mật khẩu.', case when gg then v end);   -- Google đã xác minh chủ hộp thư mới nhắc địa chỉ cũ
      end if;
      if tra is null and coalesce(c.bat, true) and not gg then
        select s.dung into v from mail_sai s where s.ten = dm;
        if v is not null then
          v := split_part(em, '@', 1) || '@' || v;
          ma := 'MAIL_SAI'; tra := _tu_choi(ma, 'Mail bị gõ nhầm. Ý bạn là ' || v || '?', v);
        elsif _mail_rac(dm) then
          ma := 'MAIL_RAC'; tra := _tu_choi(ma, 'Mail dùng một lần không đăng ký được. Hãy dùng Gmail hoặc mail thật của bạn.');
        end if;
      end if;
      if tra is null and coalesce(c.bat, true) then
        if gg then n10 := c.gg_10p; n1g := c.gg_1g; n1n := c.gg_1n; else n10 := c.mk_10p; n1g := c.mk_1g; n1n := c.mk_1n; end if;
        if m is not null and not (m = any (c.mang_tha))
           and not (rl_hit('su:' || k || ':10p:' || m, n10, 600) and rl_hit('su:' || k || ':1g:' || m, n1g, 3600) and rl_hit('su:' || k || ':1n:' || m, n1n, 86400)) then
          ma := 'QUA_NHIEU';
          tra := _tu_choi(ma, 'Mạng của bạn vừa tạo nhiều tài khoản. ' || case when gg then 'Thử lại sau 1 giờ.' else 'Bấm Tiếp tục với Google để vào ngay, hoặc thử lại sau 1 giờ.' end);
        elsif (gg and not rl_hit('su:gg:ca:10p', c.ca_gg_10p, 600))
           or (not gg and not (rl_hit('su:mk:ca:10p', c.ca_mk_10p, 600) and rl_hit('su:mk:ca:1g', c.ca_mk_1g, 3600))) then
          ma := 'DANG_CHAN';
          tra := _tu_choi(ma, 'Shop đang chặn tạo tài khoản hàng loạt. ' || case when gg then 'Thử lại sau ít phút.' else 'Bấm Tiếp tục với Google để vào ngay, hoặc thử lại sau ít phút.' end);
          perform _alert('crit', 'signup_flood', null, 'Có người đang tạo tài khoản hàng loạt (' || case when gg then 'Google' else 'mật khẩu' end
            || '). Shop đã tự chặn, khách thật vẫn vào được bằng Google.', jsonb_build_object('cach', k), 'signup_flood:' || k || ':' || to_char(now(), 'YYYYMMDDHH24'));
        end if;
      end if;
    end if;
    insert into signup_log(cach, mang, duoi, kq) values (k, m, left(dm, 80), coalesce(ma, 'ok'));
  exception when others then
    raise warning 'hook_before_user_created bỏ qua: %', sqlerrm;                                       -- lỗi trong phần chặn không được làm khách thật mất đường vào
    return '{}'::jsonb;
  end;
  return coalesce(tra, '{}'::jsonb);
end $$;

-- ---------- 4. Tạo hồ sơ khách: như cũ, thêm đặt tên cho tài khoản Google ----------
create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = 'public' as $$
declare un text; tha boolean := exists (select 1 from signup_guard_cfg g where g.id = 1 and lower(new.email) = any (g.mail_tha));
begin
  if coalesce(new.raw_app_meta_data ->> 'provider', '') = 'google' then
    un := _ten_tu_google(coalesce(new.raw_user_meta_data ->> 'full_name', new.raw_user_meta_data ->> 'name'), new.id);
  else
    un := coalesce(nullif(new.raw_user_meta_data ->> 'username', ''), 'user_' || substr(replace(new.id::text, '-', ''), 1, 8));
  end if;
  if _name_blocked(un, case when tha then null else new.email end) is not null then
    raise exception 'NAME_RESERVED: tên đăng nhập / email giống tên của shop — không dùng được';
  end if;
  insert into profiles(id, username, email) values (new.id, un, new.email);
  return new;
end $$;

-- ---------- 5. Canh việc nối Google vào tài khoản (chạy trong lúc Supabase nối, không qua mặt được từ web) ----------
--   · Tài khoản admin: không bao giờ nối được.
--   · Tài khoản có mật khẩu từ trước: chỉ Gmail / mail công ty do Google quản lý mới tự nối (Google chắc chắn chủ hộp thư), và phải xác nhận 1 lần
--     (gõ mật khẩu cũ hoặc đặt mật khẩu mới) — chặn kẻ xấu đăng ký trước bằng mail của người khác rồi chờ nạn nhân vào.
create or replace function public.cb_identity_guard() returns trigger
language plpgsql security definer set search_path = '' as $$
declare mk text; ml text := lower(coalesce(new.identity_data ->> 'email', '')); dm text := split_part(lower(coalesce(new.identity_data ->> 'email', '')), '@', 2); hoi boolean := false;
begin
  if new.provider in ('email', 'phone') then return new; end if;
  if exists (select 1 from public.profiles p where p.id = new.user_id and p.role = 'admin') then
    raise exception 'ADMIN_PROTECTED: tài khoản admin không nối với Google' using errcode = '42501';
  end if;
  if new.provider <> 'google' then raise exception 'KHONG_HO_TRO: chỉ hỗ trợ Google' using errcode = '42501'; end if;
  if exists (select 1 from auth.identities i where i.user_id = new.user_id and i.provider = 'google') then
    raise exception 'GG_DA_NOI: tài khoản này đã nối một Google khác' using errcode = '42501';
  end if;
  select coalesce(x.encrypted_password, '') into mk from auth.users x where x.id = new.user_id;
  if mk <> '' then
    delete from public.google_link_cho c where c.user_id = new.user_id and c.het_han > now();           -- chính chủ vừa bấm « Liên kết Google » trong Bảo mật
    if not found then
      if dm not in ('gmail.com', 'googlemail.com') and coalesce(new.identity_data -> 'custom_claims' ->> 'hd', new.identity_data ->> 'hd', '') = '' then
        raise exception 'GG_KHONG_TU_NOI: hãy đăng nhập bằng mật khẩu rồi liên kết Google trong Bảo mật' using errcode = '42501';
      end if;
      hoi := true;
    end if;
  end if;
  insert into public.google_links(user_id, mail, can_hoi, mk_cu, luc, xong_luc)
    values (new.user_id, ml, hoi, case when mk <> '' then md5(mk) end, now(), case when hoi then null else now() end)
  on conflict (user_id) do update set mail = excluded.mail, can_hoi = excluded.can_hoi, mk_cu = excluded.mk_cu, luc = excluded.luc, xong_luc = excluded.xong_luc;
  return new;
end $$;
drop trigger if exists zz_cb_identity_guard on auth.identities;
create trigger zz_cb_identity_guard before insert on auth.identities for each row execute function public.cb_identity_guard();

-- ---------- 6. Hàm cho trang /google và hộp Bảo mật ----------
-- Phiên hiện tại có vừa đăng nhập bằng 1 trong các cách p_cach trong 15 phút không.
create or replace function public._vua_vao(p_cach text[]) returns boolean
language sql stable set search_path = '' as $$
  select exists (select 1 from jsonb_array_elements(case when jsonb_typeof(auth.jwt() -> 'amr') = 'array' then auth.jwt() -> 'amr' else '[]'::jsonb end) a
                  where jsonb_typeof(a) = 'object' and a ->> 'method' = any (p_cach)
                    and coalesce(nullif(a ->> 'timestamp', ''), '0')::numeric > extract(epoch from now()) - 900)
$$;

create or replace function public.google_after() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare me uuid := auth.uid(); p record; g record; u record;
begin
  if me is null then raise exception 'NOT_LOGGED_IN'; end if;
  select x.username, x.locked into p from public.profiles x where x.id = me;
  select x.email, x.created_at, coalesce(x.encrypted_password, '') <> '' as co_mk into u from auth.users x where x.id = me;
  select x.mail, x.can_hoi into g from public.google_links x where x.user_id = me;
  return jsonb_build_object('ten', p.username, 'email', u.email, 'khoa', coalesce(p.locked, false),
    'gg', exists (select 1 from auth.identities i where i.user_id = me and i.provider = 'google'), 'gg_mail', g.mail,
    'can_hoi', coalesce(g.can_hoi, false), 'moi', u.created_at > now() - interval '2 minutes', 'co_mk', u.co_mk);
end $$;

create or replace function public.google_xong(p_cach text) returns boolean
language plpgsql volatile security definer set search_path = '' as $$
declare me uuid := auth.uid(); g public.google_links; mk text;
begin
  if me is null then raise exception 'NOT_LOGGED_IN'; end if;
  select * into g from public.google_links x where x.user_id = me for update;
  if not found then raise exception 'CHUA_NOI'; end if;
  if p_cach = 'mk' then
    if not public._vua_vao(array['password']) then raise exception 'CAN_MK'; end if;
  elsif p_cach = 'moi' then
    if not public._vua_vao(array['oauth', 'id_token']) then raise exception 'CAN_GG'; end if;
    select coalesce(x.encrypted_password, '') into mk from auth.users x where x.id = me;
    if mk = '' or md5(mk) is not distinct from g.mk_cu then raise exception 'CHUA_DOI_MK'; end if;
    delete from auth.sessions s where s.user_id = me and s.id::text <> coalesce(auth.jwt() ->> 'session_id', '');
  else raise exception 'SAI_CACH'; end if;
  update public.google_links x set can_hoi = false, xong_luc = now() where x.user_id = me;
  return true;
end $$;

-- Chính chủ mở cửa 10 phút để nối Google (phải vừa gõ mật khẩu ≤ 15 phút → lấy trộm phiên đang mở cũng không nối lén được).
create or replace function public.google_lienket() returns boolean
language plpgsql volatile security definer set search_path = '' as $$
declare me uuid := auth.uid();
begin
  if me is null then raise exception 'NOT_LOGGED_IN'; end if;
  if exists (select 1 from public.profiles p where p.id = me and p.role = 'admin') then raise exception 'ADMIN_PROTECTED'; end if;
  if exists (select 1 from auth.identities i where i.user_id = me and i.provider = 'google') then raise exception 'GG_DA_NOI'; end if;
  if not public._vua_vao(array['password']) then raise exception 'CAN_MK'; end if;
  insert into public.google_link_cho(user_id, het_han) values (me, now() + interval '10 minutes')
    on conflict (user_id) do update set het_han = excluded.het_han;
  return true;
end $$;

-- ---------- 7. Trao phiên từ trình duyệt sang app (Android / máy tính) bằng mã dùng 1 lần + PKCE ----------
create or replace function public.app_vao_gui(p_khoa text, p_rt text, p_app text) returns text
language plpgsql volatile security definer set search_path = '' as $$
declare me uuid := auth.uid(); ma text;
begin
  if me is null then raise exception 'NOT_LOGGED_IN'; end if;
  if exists (select 1 from public.profiles p where p.id = me and (p.role = 'admin' or p.locked)) then raise exception 'ADMIN_PROTECTED'; end if;
  if coalesce(p_khoa, '') !~ '^[A-Za-z0-9_-]{43}$' or length(coalesce(p_rt, '')) not between 8 and 400 or coalesce(p_app, '') not in ('android', 'pc') then raise exception 'APP_MA_SAI'; end if;
  if exists (select 1 from public.google_links g where g.user_id = me and g.can_hoi) then raise exception 'CAN_HOI'; end if;
  delete from public.app_vao a where a.het_han < now() or a.user_id = me;
  ma := encode(extensions.gen_random_bytes(32), 'hex');
  insert into public.app_vao(ma_bam, khoa, rt, app, user_id, het_han)
    values (encode(extensions.digest(ma, 'sha256'), 'hex'), p_khoa, p_rt, p_app, me, now() + interval '3 minutes');
  return ma;
end $$;

create or replace function public.app_vao_lay(p_ma text, p_goc text) returns jsonb
language plpgsql volatile security definer set search_path = '' as $$
declare a public.app_vao;
begin
  if coalesce(p_ma, '') !~ '^[0-9a-f]{64}$' or coalesce(p_goc, '') !~ '^[A-Za-z0-9_-]{43,128}$' then raise exception 'APP_MA_SAI'; end if;
  delete from public.app_vao x where x.ma_bam = encode(extensions.digest(p_ma, 'sha256'), 'hex') returning * into a;      -- dùng 1 lần: sai khoá cũng mất mã
  if a.ma_bam is null or a.het_han < now()
     or a.khoa <> translate(rtrim(encode(extensions.digest(p_goc, 'sha256'), 'base64'), '='), '+/', '-_') then
    return jsonb_build_object('loi', 'APP_MA_SAI');                                                    -- trả lỗi dạng dữ liệu để lệnh xoá ở trên được giữ
  end if;
  return jsonb_build_object('rt', a.rt);
end $$;

-- ---------- 8. Hỏi trước khi đăng ký bằng mật khẩu: như cũ + báo mail rác / mail gõ nhầm ----------
create or replace function public.signup_check(p_username text, p_email text) returns text
language plpgsql stable security definer set search_path = 'public' as $$
declare why text; em text := lower(btrim(left(coalesce(p_email, ''), 320))); v text;
begin
  why := _name_blocked(left(coalesce(p_username, ''), 100), em);
  if why = 'username' then return 'reserved_name'; end if;
  if why = 'email' then return 'reserved_email'; end if;
  if exists (select 1 from profiles where lower(username) = lower(coalesce(p_username, ''))) then return 'taken'; end if;
  if coalesce((select bat from signup_guard_cfg where id = 1), true) then
    select s.dung into v from mail_sai s where s.ten = split_part(em, '@', 2);
    if v is not null then return 'mail_sai:' || split_part(em, '@', 1) || '@' || v; end if;
    if _mail_rac(split_part(em, '@', 2)) then return 'mail_rac'; end if;
  end if;
  return 'ok';
end $$;

-- ---------- 9. Cho trang quản trị ----------
create or replace function public.admin_signup_watch() returns jsonb
language plpgsql stable security definer set search_path = 'public' as $$
begin
  if not is_admin() then raise exception 'not admin'; end if;
  return jsonb_build_object(
    'cfg', (select to_jsonb(c) from signup_guard_cfg c where id = 1),
    'ngay', (select coalesce(jsonb_object_agg(k, n), '{}') from (select cach || ':' || kq as k, count(*) as n from signup_log where luc > now() - interval '24 hours' group by 1) x),
    'gio', (select count(*) from signup_log where luc > now() - interval '1 hour' and kq = 'ok'),
    'google', (select count(*) from google_links),
    'mail_rac', (select count(*) from mail_rac));
end $$;
create or replace function public.admin_signup_guard_set(p jsonb) returns jsonb
language plpgsql volatile security definer set search_path = 'public' as $$
begin
  if not is_admin() then raise exception 'not admin'; end if;
  update signup_guard_cfg set bat = coalesce((p ->> 'bat')::boolean, bat), tam_dung = coalesce((p ->> 'tam_dung')::boolean, tam_dung) where id = 1;
  return admin_signup_watch();
end $$;

-- ---------- 10. Quyền gọi ----------
do $$ declare f text; begin
  foreach f in array array['_mang(text)','_mail_rac(text)','_ten_tu_google(text,uuid)','_tu_choi(text,text,text)','_vua_vao(text[])','hook_before_user_created(jsonb)',
      'handle_new_user()','cb_identity_guard()','google_after()','google_xong(text)','google_lienket()','app_vao_gui(text,text,text)','app_vao_lay(text,text)','admin_signup_watch()','admin_signup_guard_set(jsonb)'] loop
    execute 'revoke all on function public.' || f || ' from public, anon, authenticated';
  end loop;
  foreach f in array array['google_after()','google_xong(text)','google_lienket()','app_vao_gui(text,text,text)','admin_signup_watch()','admin_signup_guard_set(jsonb)'] loop
    execute 'grant execute on function public.' || f || ' to authenticated';
  end loop;
end $$;
grant execute on function public.app_vao_lay(text, text) to anon, authenticated;
grant usage on schema public to supabase_auth_admin;
grant execute on function public.hook_before_user_created(jsonb) to supabase_auth_admin;

-- ---------- 11. Dọn nhật ký hằng ngày ----------
select cron.schedule('cb-signup-don', '17 20 * * *', $c$
  delete from public.signup_log where luc < now() - interval '30 days';
  delete from public.google_link_cho where het_han < now();
  delete from public.app_vao where het_han < now();
$c$);

update public.settings set data = data || '{"signup_v": 127}'::jsonb where id = 1;
