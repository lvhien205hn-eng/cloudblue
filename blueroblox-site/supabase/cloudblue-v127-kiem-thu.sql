-- =====================================================================================================
-- CloudBlue v127 (02/01/2027 · #169 + #178) — KIỂM THỬ (không để lại dấu: cuối khối raise exception 'KETQUA …' → tự ROLLBACK)
--   Chạy SAU cloudblue-v127-dang-nhap-google.sql + cloudblue-v127-mail-rac.sql. Kết quả nằm trong thông báo lỗi:
--   {"ok": …, "n": số ca, "fail": […], "dat": […]}. KHÔNG in tên / mail / mã khách.
-- =====================================================================================================
do $t$
declare
  dat jsonb := '[]'; hong jsonb := '[]'; ip4 text := '203.0.113.77'; r jsonb; s text; i int; v text; w text; b boolean;
  u1 uuid := gen_random_uuid(); u2 uuid := gen_random_uuid(); u3 uuid := gen_random_uuid(); u4 uuid := gen_random_uuid(); u5 uuid := gen_random_uuid(); adm uuid;
  s1 uuid := gen_random_uuid(); s2 uuid := gen_random_uuid(); goc text := repeat('Ab9_-', 10); khoa text; ma text; n0 int;
  function_list text[] := array['hook_before_user_created(jsonb)','_mail_rac(text)','_mang(text)','_ten_tu_google(text,uuid)','_tu_choi(text,text,text)','_vua_vao(text[])','handle_new_user()','cb_identity_guard()'];
begin
  -- tiện ích: ghi kết quả 1 ca
  create temp table _kq(ten text, dat boolean, thuc text) on commit drop;
  create function pg_temp.ck(p_ten text, p_dat boolean, p_thuc text default '') returns void language sql as 'insert into _kq values ($1, coalesce($2, false), $3)';
  create function pg_temp.su(p_mail text, p_ip text, p_gg boolean default false, p_ten text default 'khachthu_01') returns text language sql as $f$
    select coalesce(substring(public.hook_before_user_created(jsonb_build_object('metadata', jsonb_build_object('ip_address', $2, 'name', 'before-user-created'),
      'user', jsonb_build_object('email', $1, 'app_metadata', jsonb_build_object('provider', case when $3 then 'google' else 'email' end),
      'user_metadata', case when $3 then jsonb_build_object('full_name', 'Nguyễn Văn Hiên') else jsonb_build_object('username', $4) end))) -> 'error' ->> 'message' from '\[([A-Z_]+(:[^\]]*)?)\]'), 'ok') $f$;
  create function pg_temp.vai(p_id uuid, p_cach text, p_ses uuid, p_tuoi int default 5) returns void language sql as $f$
    select set_config('request.jwt.claims', jsonb_build_object('sub', $1, 'role', 'authenticated', 'session_id', $3, 'aal', 'aal1',
      'amr', jsonb_build_array(jsonb_build_object('method', $2, 'timestamp', extract(epoch from now())::bigint - $4)))::text, true) $f$;
  create function pg_temp.taonguoi(p_id uuid, p_mail text, p_mk text, p_cach text, p_ten text) returns void language sql as $f$
    insert into auth.users(instance_id, id, aud, role, email, encrypted_password, raw_app_meta_data, raw_user_meta_data, created_at, updated_at, email_confirmed_at)
    values ('00000000-0000-0000-0000-000000000000', $1, 'authenticated', 'authenticated', $2, $3, jsonb_build_object('provider', $4),
      case when $4 = 'google' then jsonb_build_object('full_name', $5, 'email', $2) else jsonb_build_object('username', $5) end, now(), now(), now()) $f$;
  create function pg_temp.noi(p_id uuid, p_mail text, p_sub text, p_hd text default null) returns text language plpgsql as $f$
    begin
      insert into auth.identities(provider_id, user_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
      values ($3, $1, jsonb_build_object('sub', $3, 'email', $2) || case when $4 is null then '{}'::jsonb else jsonb_build_object('custom_claims', jsonb_build_object('hd', $4)) end, 'google', now(), now(), now());
      return 'ok';
    exception when others then return split_part(sqlerrm, ':', 1); end $f$;
  delete from rate_limits where key like 'su:%'; update signup_guard_cfg set bat = true, tam_dung = false, mang_tha = '{}', mail_tha = '{}' where id = 1;
  select count(*) into n0 from signup_log;

  -- A. hộp thư / mạng / tên
  perform pg_temp.ck('A1 gmail bỏ chấm + cộng', mail_key(' Le.Van.A+shop@GoogleMail.com ') = 'levana@gmail.com', mail_key(' Le.Van.A+shop@GoogleMail.com '));
  perform pg_temp.ck('A2 mail khác giữ chấm', mail_key('a.b+x@outlook.com') = 'a.b@outlook.com');
  perform pg_temp.ck('A3 không phải mail', mail_key('abc') is null and mail_key(null) is null);
  perform pg_temp.ck('A4 IPv6 gộp /64', _mang('2001:db8:1:2:aaaa::1') = _mang('2001:db8:1:2:bbbb::9') and _mang('2001:db8:1:2::1') <> _mang('2001:db8:1:3::1'), _mang('2001:db8:1:2:aaaa::1'));
  perform pg_temp.ck('A5 IP hỏng', _mang('abc') is null and _mang(null) is null);
  v := _ten_tu_google('Nguyễn Văn Hiên', u1); perform pg_temp.ck('A6 tên từ Google', v ~ '^Hien[0-9]{4,6}$', 'dạng Hien + số: ' || (v ~ '^Hien[0-9]{4,6}$')::text);
  perform pg_temp.ck('A7 tên chữ Nhật → mã', _ten_tu_google('田中', u1) like 'user\_%');
  perform pg_temp.ck('A8 tên shop → mã', _ten_tu_google('Cloud Blue', u1) ~ '^(Blue[0-9]+|user_.*)$' and _ten_tu_google('CloudBlue', u1) like 'user\_%', _ten_tu_google('CloudBlue', u1));
  perform pg_temp.ck('A9 tên dài / trống', length(_ten_tu_google(repeat('Abcdefgh', 9), u1)) <= 24 and _ten_tu_google(null, u1) like 'user\_%');
  perform pg_temp.ck('A10 tên hợp lệ với bảng', (select bool_and(_ten_tu_google(x, gen_random_uuid()) ~ '^[A-Za-z0-9_]{3,24}$') from unnest(array['Lê Đức','Ly','Ngô Ý','O''Neil','Anna-Maria','X Æ','  ','Admin','cskh']) x));

  -- B. cửa đăng ký
  perform pg_temp.ck('B1 mail thật qua', pg_temp.su('khachthu.v127@gmail.com', '203.0.113.1') = 'ok', pg_temp.su('khachthu.v127b@gmail.com', '203.0.113.2'));
  perform pg_temp.ck('B2 gõ nhầm + gợi ý', pg_temp.su('khachthu@gamil.com', '203.0.113.3') = 'MAIL_SAI:khachthu@gmail.com', pg_temp.su('khachthu@gmail.con', '203.0.113.3'));
  perform pg_temp.ck('B3 mail rác + tên miền con', pg_temp.su('a@mailinator.com', '203.0.113.3') = 'MAIL_RAC' and pg_temp.su('a@x.y.mailinator.com', '203.0.113.3') = 'MAIL_RAC');
  perform pg_temp.ck('B4 Google không xét mail rác', pg_temp.su('a@mailinator.com', '203.0.113.4', true) = 'ok');
  select p.email into v from profiles p where p.email ~ '^[a-z0-9]{6,}@gmail\.com$' and p.role = 'user' limit 1;
  w := substr(v, 1, 3) || '.' || substr(v, 4);
  perform pg_temp.ck('B5 cùng hộp thư thêm dấu chấm', pg_temp.su(w, '203.0.113.5') = 'MAIL_TRUNG', split_part(pg_temp.su(w, '203.0.113.5'), ':', 1));
  perform pg_temp.ck('B6 Google được nhắc địa chỉ cũ', pg_temp.su(w, '203.0.113.5', true) = 'MAIL_TRUNG:' || v);
  perform pg_temp.ck('B7 mật khẩu KHÔNG lộ địa chỉ cũ', position('@' in pg_temp.su(w, '203.0.113.5')) = 0);
  perform pg_temp.ck('B8 tên shop bị cấm', pg_temp.su('a1b2c3@gmail.com', '203.0.113.6', false, 'cloudblue_vn') = 'TEN_CAM' and pg_temp.su('cloudblue.hotro@gmail.com', '203.0.113.6', true) = 'TEN_CAM');
  update signup_guard_cfg set mail_tha = array['cloudblue.hotro@gmail.com'];
  perform pg_temp.ck('B9 mail của chính shop được tha', pg_temp.su('CloudBlue.HoTro@gmail.com', '203.0.113.6', true) = 'ok');
  s := ''; for i in 1..6 loop s := s || pg_temp.su('kt' || i || 'x@gmail.com', ip4) || ' '; end loop;
  perform pg_temp.ck('B10 mật khẩu: 4 lượt / 10 phút / mạng', s = 'ok ok ok ok QUA_NHIEU QUA_NHIEU ', s);
  perform pg_temp.ck('B11 cùng mạng đó Google vẫn vào', pg_temp.su('ktgg@gmail.com', ip4, true) = 'ok');
  s := ''; for i in 1..8 loop s := s || pg_temp.su('kg' || i || 'x@gmail.com', ip4, true) || ' '; end loop;
  perform pg_temp.ck('B12 Google: 8 lượt / 10 phút / mạng', s = repeat('ok ', 7) || 'QUA_NHIEU ', s);
  s := ''; for i in 1..5 loop s := s || pg_temp.su('k6' || i || 'x@gmail.com', '2001:db8:9:9::' || i) || ' '; end loop;
  perform pg_temp.ck('B13 IPv6 đổi đuôi vẫn bị đếm chung', s = 'ok ok ok ok QUA_NHIEU ', s);
  update signup_guard_cfg set mang_tha = array[ip4]; perform pg_temp.ck('B14 mạng được miễn', pg_temp.su('ktmien@gmail.com', ip4) = 'ok'); update signup_guard_cfg set mang_tha = '{}';
  delete from rate_limits where key like 'su:%'; update signup_guard_cfg set ca_mk_10p = 5;
  s := ''; for i in 1..7 loop s := s || pg_temp.su('ca' || i || 'x@gmail.com', '198.51.100.' || i) || ' '; end loop;
  perform pg_temp.ck('B15 cả shop: quá ngưỡng thì chặn mật khẩu', s = 'ok ok ok ok ok DANG_CHAN DANG_CHAN ', s);
  perform pg_temp.ck('B16 … Google vẫn mở', pg_temp.su('cagg@gmail.com', '198.51.100.50', true) = 'ok');
  perform pg_temp.ck('B17 … báo động đúng 1 lần / giờ', (select count(*) from sec_alerts where kind = 'signup_flood' and key like 'signup_flood:mk:' || to_char(now(), 'YYYYMMDDHH24')) = 1);
  update signup_guard_cfg set tam_dung = true; perform pg_temp.ck('B18 tạm dừng', pg_temp.su('td@gmail.com', '198.51.100.60', true) = 'TAM_DUNG'); update signup_guard_cfg set tam_dung = false;
  update signup_guard_cfg set bat = false; perform pg_temp.ck('B19 tắt chặn khẩn', pg_temp.su('a@mailinator.com', '198.51.100.1') = 'ok'); update signup_guard_cfg set bat = true, ca_mk_10p = 40;
  perform pg_temp.ck('B20 sự kiện lạ không chặn khách', hook_before_user_created('{}') = '{}' and hook_before_user_created(null) = '{}');
  r := hook_before_user_created(jsonb_build_object('user', jsonb_build_object('email', 'a@mailinator.com')));
  perform pg_temp.ck('B21 dạng lỗi đúng chuẩn Supabase', (r -> 'error' ->> 'http_code') = '403' and r -> 'error' ->> 'message' like '%[MAIL_RAC]', r::text);
  perform pg_temp.ck('B22 có ghi nhật ký', (select count(*) from signup_log) - n0 > 30);
  perform pg_temp.ck('B23 hỏi trước: gợi ý / rác / như cũ', signup_check('khachthu_x1', 'abc@gmai.com') = 'mail_sai:abc@gmail.com' and signup_check('khachthu_x1', 'a@mailinator.com') = 'mail_rac'
    and signup_check('khachthu_x1', 'abc@gmail.com') = 'ok' and signup_check('cloudblue1', 'abc@gmail.com') = 'reserved_name' and signup_check('khachthu_x1', 'cloudblue@gmail.com') = 'reserved_email');

  -- C. tài khoản + nối Google
  perform pg_temp.taonguoi(u1, 'kt1-v127@example.com', '', 'google', 'Trần Thị Mai');
  perform pg_temp.ck('C1 tài khoản Google có hồ sơ + tên', (select username ~ '^Mai[0-9]{4,6}$' and balance = 0 and role = 'user' from profiles where id = u1));
  w := pg_temp.noi(u1, 'kt1-v127@example.com', 'sub-1');
  perform pg_temp.ck('C2 nối danh tính mới', w = 'ok' and (select not can_hoi from google_links where user_id = u1));
  perform pg_temp.taonguoi(u2, 'kt2-v127@example.com', '$2a$10$matkhaucu', 'email', 'kt2_v127');
  perform pg_temp.ck('C3 đăng ký mật khẩu giữ tên khách chọn', (select username = 'kt2_v127' from profiles where id = u2));
  perform pg_temp.ck('C4 mail thường không tự nối', pg_temp.noi(u2, 'kt2-v127@example.com', 'sub-2') = 'GG_KHONG_TU_NOI');
  w := pg_temp.noi(u2, 'kt2-v127@example.com', 'sub-2', 'example.com');
  perform pg_temp.ck('C5 mail công ty Google quản lý → nối, phải hỏi', w = 'ok' and (select can_hoi and mk_cu = md5('$2a$10$matkhaucu') from google_links where user_id = u2));
  perform pg_temp.ck('C6 không nối Google thứ hai', pg_temp.noi(u2, 'khac@gmail.com', 'sub-22') = 'GG_DA_NOI');
  perform pg_temp.taonguoi(u3, 'kt3-v127@example.com', '$2a$10$mk3', 'email', 'kt3_v127');
  w := pg_temp.noi(u3, 'kt3.v127@gmail.com', 'sub-3');
  perform pg_temp.ck('C7 Gmail trùng → nối, phải hỏi', w = 'ok' and (select can_hoi from google_links where user_id = u3));
  select id into adm from profiles where role = 'admin' limit 1;
  perform pg_temp.ck('C8 admin không bao giờ nối', pg_temp.noi(adm, 'x@gmail.com', 'sub-adm') = 'ADMIN_PROTECTED');
  begin perform pg_temp.taonguoi(gen_random_uuid(), 'cloudblue.gia@example.com', '', 'google', 'Ai Do'); b := false; exception when others then b := sqlerrm like 'NAME_RESERVED%'; end;
  perform pg_temp.ck('C9 mail giống tên shop vẫn bị chặn ở tầng dưới', b);

  -- D. phiên đăng nhập
  perform set_config('request.jwt.claims', '', true);
  begin perform google_after(); b := false; exception when others then b := sqlerrm = 'NOT_LOGGED_IN'; end; perform pg_temp.ck('D1 chưa đăng nhập', b);
  insert into auth.sessions(id, user_id, created_at, updated_at) values (s1, u3, now(), now()), (s2, u3, now(), now());
  perform pg_temp.vai(u3, 'oauth', s1); r := google_after();
  perform pg_temp.ck('D2 trả đủ tin', (r ->> 'can_hoi')::boolean and (r ->> 'gg')::boolean and (r ->> 'co_mk')::boolean and (r ->> 'moi')::boolean and r ->> 'ten' = 'kt3_v127' and not (r ->> 'khoa')::boolean);
  begin perform google_xong('mk'); b := false; exception when others then b := sqlerrm = 'CAN_MK'; end; perform pg_temp.ck('D3 phiên Google không tự nhận là đã gõ mật khẩu', b);
  begin perform google_xong('moi'); b := false; exception when others then b := sqlerrm = 'CHUA_DOI_MK'; end; perform pg_temp.ck('D4 chưa đổi mật khẩu thì chưa xong', b);
  begin perform app_vao_gui(repeat('a', 43), 'rt-abcdefgh', 'android'); b := false; exception when others then b := sqlerrm = 'CAN_HOI'; end; perform pg_temp.ck('D5 chưa xác nhận thì không trao phiên cho app', b);
  update auth.users set encrypted_password = '$2a$10$moi' where id = u3;
  perform pg_temp.vai(u3, 'oauth', s1, 1200);
  begin perform google_xong('moi'); b := false; exception when others then b := sqlerrm = 'CAN_GG'; end; perform pg_temp.ck('D6 phiên Google quá 15 phút', b);
  perform pg_temp.vai(u3, 'oauth', s1);
  b := google_xong('moi');
  perform pg_temp.ck('D7 đặt mật khẩu mới → xong, thiết bị khác văng', b and not (google_after() ->> 'can_hoi')::boolean and (select count(*) = 1 and bool_and(id = s1) from auth.sessions where user_id = u3));
  perform pg_temp.vai(u2, 'password', s2, 1000);
  begin perform google_xong('mk'); b := false; exception when others then b := sqlerrm = 'CAN_MK'; end; perform pg_temp.ck('D8 mật khẩu gõ quá 15 phút', b);
  perform pg_temp.vai(u2, 'password', s2); b := google_xong('mk');
  perform pg_temp.ck('D9 gõ đúng mật khẩu cũ → xong', b and not (google_after() ->> 'can_hoi')::boolean);
  perform pg_temp.taonguoi(u4, 'kt4-v127@example.com', '$2a$10$mk4', 'email', 'kt4_v127');
  perform pg_temp.vai(u4, 'password', s2, 3000);
  begin perform google_lienket(); b := false; exception when others then b := sqlerrm = 'CAN_MK'; end; perform pg_temp.ck('D10 liên kết phải vừa gõ mật khẩu', b);
  perform pg_temp.vai(u4, 'password', s2);
  b := google_lienket(); w := pg_temp.noi(u4, 'kt-khac@outlook.com', 'sub-4');
  perform pg_temp.ck('D11 liên kết mail khác, không hỏi lại', b and w = 'ok' and (select not can_hoi from google_links where user_id = u4) and not exists (select 1 from google_link_cho where user_id = u4));
  begin perform google_lienket(); b := false; exception when others then b := sqlerrm = 'GG_DA_NOI'; end; perform pg_temp.ck('D12 đã nối rồi', b);
  perform pg_temp.vai(adm, 'password', s2);
  begin perform google_lienket(); b := false; exception when others then b := sqlerrm = 'ADMIN_PROTECTED'; end; perform pg_temp.ck('D13 admin không liên kết', b);
  begin perform app_vao_gui(repeat('a', 43), 'rt-abcdefgh', 'android'); b := false; exception when others then b := sqlerrm = 'ADMIN_PROTECTED'; end; perform pg_temp.ck('D14 admin không trao phiên cho app', b);

  -- E. trao phiên cho app
  khoa := translate(rtrim(encode(extensions.digest(goc, 'sha256'), 'base64'), '='), '+/', '-_');
  perform pg_temp.vai(u1, 'oauth', s2); ma := app_vao_gui(khoa, 'rt-thu-nghiem-1', 'android');
  perform pg_temp.ck('E1 mã 64 ký tự, không lưu mã thật', ma ~ '^[0-9a-f]{64}$' and not exists (select 1 from app_vao where ma_bam = ma));
  perform pg_temp.ck('E2 đổi đúng khoá', app_vao_lay(ma, goc) ->> 'rt' = 'rt-thu-nghiem-1');
  perform pg_temp.ck('E3 dùng 1 lần', app_vao_lay(ma, goc) ->> 'loi' = 'APP_MA_SAI');
  ma := app_vao_gui(khoa, 'rt-thu-nghiem-2', 'pc');
  perform pg_temp.ck('E4 sai khoá → mất mã luôn', app_vao_lay(ma, repeat('Zz9_-', 10)) ->> 'loi' = 'APP_MA_SAI' and app_vao_lay(ma, goc) ->> 'loi' = 'APP_MA_SAI');
  ma := app_vao_gui(khoa, 'rt-thu-nghiem-3', 'pc'); update app_vao set het_han = now() - interval '1 second';
  perform pg_temp.ck('E5 hết hạn', app_vao_lay(ma, goc) ->> 'loi' = 'APP_MA_SAI');
  begin perform app_vao_gui('ngan', 'rt-abcdefgh', 'android'); b := false; exception when others then b := sqlerrm = 'APP_MA_SAI'; end; perform pg_temp.ck('E6 khoá sai dạng', b);
  perform set_config('request.jwt.claims', '', true); update profiles set locked = true where id = u1; perform pg_temp.vai(u1, 'oauth', s2);
  begin perform app_vao_gui(khoa, 'rt-abcdefgh', 'android'); b := false; exception when others then b := true; end; perform pg_temp.ck('E7 tài khoản bị khoá', b);

  -- F. quyền
  perform pg_temp.ck('F1 khách không đọc được bảng', (select bool_and(not has_table_privilege('anon', 'public.' || x, 'SELECT') and not has_table_privilege('authenticated', 'public.' || x, 'SELECT,INSERT,UPDATE,DELETE'))
    from unnest(array['mail_rac','mail_sai','signup_guard_cfg','signup_log','google_links','google_link_cho','app_vao']) x));
  perform pg_temp.ck('F2 khách không gọi được hàm trong', (select bool_and(not has_function_privilege('anon', 'public.' || x, 'EXECUTE') and not has_function_privilege('authenticated', 'public.' || x, 'EXECUTE')) from unnest(function_list) x));
  perform pg_temp.ck('F3 Supabase Auth gọi được cửa', has_function_privilege('supabase_auth_admin', 'public.hook_before_user_created(jsonb)', 'EXECUTE'));
  perform pg_temp.ck('F4 khách lạ không gọi hàm cần đăng nhập', (select bool_and(not has_function_privilege('anon', 'public.' || x, 'EXECUTE') and has_function_privilege('authenticated', 'public.' || x, 'EXECUTE'))
    from unnest(array['google_after()','google_xong(text)','google_lienket()','app_vao_gui(text,text,text)','admin_signup_watch()','admin_signup_guard_set(jsonb)']) x));
  perform pg_temp.ck('F5 app lấy phiên khi chưa đăng nhập', has_function_privilege('anon', 'public.app_vao_lay(text,text)', 'EXECUTE'));
  perform pg_temp.vai(u2, 'password', s2);
  begin perform admin_signup_watch(); b := false; exception when others then b := sqlerrm = 'not admin'; end; perform pg_temp.ck('F6 khách không xem được bảng canh', b);
  perform pg_temp.ck('F7 danh sách mail rác đã nạp', (select count(*) from mail_rac) > 10000, (select count(*)::text from mail_rac));

  select jsonb_agg(ten || case when thuc <> '' then ' | ' || thuc else '' end) filter (where q.dat), jsonb_agg(jsonb_build_object('ten', ten, 'thuc', thuc)) filter (where not q.dat), count(*) into dat, hong, i from _kq q;
  raise exception 'KETQUA %', jsonb_build_object('ok', hong is null, 'n', i, 'fail', coalesce(hong, '[]'), 'dat', dat)::text;
end $t$;
