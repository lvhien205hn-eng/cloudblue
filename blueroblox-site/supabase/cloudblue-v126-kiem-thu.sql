-- =====================================================================================================
-- CloudBlue v126 — KIỂM THỬ (không để lại dấu): proxy hết hạn quá 5 giờ tự biến mất + doanh thu proxy.
-- Mua / gia hạn THẬT bằng hàm khách dùng (px_buy, px_my_renew) trong 1 khối DO, kết thúc bằng raise exception
-- 'KETQUA …' → tự ROLLBACK mọi thay đổi (số dư, đơn, proxy). Đọc kết quả trong thông báo lỗi:
-- {"ok": true/false, "fail": [...tên ca hỏng], "n": số ca}.
-- =====================================================================================================
do $t$
declare
  kq jsonb := '[]'::jsonb; fails jsonb; c jsonb;
  adm uuid; u uuid; u2 uuid; hst uuid; s px_settings; g int;
  r0 jsonb; r1 jsonb; r2 jsonb; s0 jsonb; s1 jsonb; my jsonb; j jsonb; l jsonb;
  ia bigint; ib bigint; ic bigint; ix bigint; iy bigint; iz bigint; msg text; pr1 bigint; pr7 bigint; t_all0 numeric; t_all1 numeric; shop0 numeric; shop1 numeric;
begin
  select * into s from px_settings where id = 1;
  g := s.grace_h;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'giữ IP 5 giờ sau hết hạn', 'dat', g = 5));
  select id into adm from profiles where role = 'admin' and not locked order by created_at limit 1;
  select p.id into u from profiles p where coalesce(p.role, '') <> 'admin' and not p.locked and not exists (select 1 from rev_exclude x where x.user_id = p.id)
     and not exists (select 1 from orders o where o.user_id = p.id) and not exists (select 1 from px_proxies y where y.user_id = p.id) order by p.created_at desc limit 1;
  select p.id into u2 from profiles p where coalesce(p.role, '') <> 'admin' and p.id <> u and not exists (select 1 from px_proxies y where y.user_id = p.id) order by p.created_at desc limit 1;
  select h.id into hst from vm_hosts h where h.status <> 'new' order by h.created_at limit 1;
  pr1 := (s.prices->'v6'->'1'->>'1')::bigint; pr7 := (s.prices->'v6'->'2'->>'7')::bigint;

  -- quyền gọi
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'anon không gọi được px_admin_revenue / _rev_events_sql', 'dat',
          not has_function_privilege('anon', 'public.px_admin_revenue(int)', 'execute') and not has_function_privilege('anon', 'public._rev_events_sql()', 'execute')
          and not has_function_privilege('authenticated', 'public._rev_events_sql()', 'execute')));

  -- số liệu TRƯỚC khi khách mua (đọc bằng quyền admin)
  perform set_config('request.jwt.claims', jsonb_build_object('sub', adm, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  r0 := px_admin_revenue(6); s0 := admin_rev_services();
  select coalesce(sum((x->>'amt')::numeric), 0), coalesce(sum((x->>'amt')::numeric) filter (where x->>'svc' = 'shop'), 0) into t_all0, shop0 from jsonb_array_elements(s0->'rows') x where x->>'p' = 'all';

  -- 3 proxy của khách u: còn hạn · hết hạn chưa quá giờ giữ · hết hạn quá giờ giữ
  perform set_config('request.jwt.claims', '', true);
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u, hst, 'v6', 's901', 1, 'pxktv126a', 'x', 7, 0, now() + interval '1 day') returning id into ia;
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u, hst, 'v6', 's902', 1, 'pxktv126b', 'x', 7, 0, now() - make_interval(hours => g) + interval '1 minute') returning id into ib;
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u, hst, 'v6', 's903', 1, 'pxktv126c', 'x', 7, 0, now() - make_interval(hours => g) - interval '1 minute') returning id into ic;
  update profiles set balance = balance + 5000000 where id = u;
  perform set_config('request.jwt.claims', jsonb_build_object('sub', u, 'role', 'authenticated')::text, true);
  my := px_my();
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'khách: còn hạn + hết hạn chưa quá 5 giờ thì hiện, quá 5 giờ thì biến mất', 'dat',
          (select jsonb_agg((x->>'id')::bigint order by (x->>'id')::bigint) from jsonb_array_elements(my->'items') x) = jsonb_build_array(ia, ib)));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'giờ gỡ (delete_at) = lúc hết hạn + 5 giờ', 'dat',
          (select (x->>'delete_at')::timestamptz - (x->>'until')::timestamptz from jsonb_array_elements(my->'items') x where (x->>'id')::bigint = ib) = make_interval(hours => 5)));
  begin perform px_my_renew(ic, 1, null); msg := 'qua'; exception when others then msg := sqlerrm; end;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'quá 5 giờ thì không gia hạn được', 'dat', msg like '%NOT_FOUND%', 'ct', msg));
  begin perform px_admin_revenue(6); msg := 'qua'; exception when others then msg := sqlerrm; end;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'khách không đọc được doanh thu', 'dat', msg like '%NOT_ADMIN%', 'ct', msg));

  -- khách MUA 2 proxy share 2 × 7 ngày rồi GIA HẠN proxy vừa hết hạn 1 ngày
  j := px_buy('v6', 2, 7, 2, null);
  l := px_my_renew(ib, 1, null);
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'mua + gia hạn chạy được', 'dat', (j->>'ok')::boolean and (l->>'ok')::boolean and (l->>'until')::timestamptz > now() + interval '23 hours', 'ct', jsonb_build_array(j->'total', l->'total')));

  -- số liệu SAU
  perform set_config('request.jwt.claims', jsonb_build_object('sub', adm, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  r1 := px_admin_revenue(6);
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'hôm nay / tháng này / tổng cộng đúng tiền khách trả', 'dat',
          (r1->>'today')::bigint - (r0->>'today')::bigint = (j->>'total')::bigint + (l->>'total')::bigint
          and (r1->>'month')::bigint - (r0->>'month')::bigint = (j->>'total')::bigint + (l->>'total')::bigint
          and (r1->>'total')::bigint - (r0->>'total')::bigint = (j->>'total')::bigint + (l->>'total')::bigint, 'ct', r1 - 'recent'));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'tách thuê mới (1 lượt · 2 proxy) và gia hạn (1 lượt)', 'dat',
          (r1->>'new_n')::int - (r0->>'new_n')::int = 1 and (r1->>'px_sold')::int - (r0->>'px_sold')::int = 2 and (r1->>'renew_n')::int - (r0->>'renew_n')::int = 1
          and (r1->>'new_amt')::bigint - (r0->>'new_amt')::bigint = (j->>'total')::bigint and (r1->>'renew_amt')::bigint - (r0->>'renew_amt')::bigint = (l->>'total')::bigint));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'theo loại: có IPv6 share 2 và IPv6 riêng', 'dat',
          exists (select 1 from jsonb_array_elements(r1->'by_type') x where x->>'kind' = 'v6' and (x->>'share')::int = 2 and (x->>'px')::int >= 2)
          and exists (select 1 from jsonb_array_elements(r1->'by_type') x where x->>'kind' = 'v6' and (x->>'share')::int = 1 and (x->>'total')::bigint >= (l->>'total')::bigint)));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'theo tháng: tháng này đứng đầu, đang tính, cộng = tháng này', 'dat',
          r1->'months'->0->>'month' = to_char(now() at time zone 'Asia/Ho_Chi_Minh', 'YYYY-MM') and (r1->'months'->0->>'closed')::boolean = false
          and (r1->'months'->0->>'amt')::bigint = (r1->>'month')::bigint));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'cộng các loại = tổng = mới + gia hạn', 'dat',
          (select sum((x->>'total')::bigint) from jsonb_array_elements(r1->'by_type') x) = (r1->>'total')::bigint and (r1->>'new_amt')::bigint + (r1->>'renew_amt')::bigint = (r1->>'total')::bigint));
  s1 := admin_rev_services();
  select coalesce(sum((x->>'amt')::numeric), 0), coalesce(sum((x->>'amt')::numeric) filter (where x->>'svc' = 'shop'), 0) into t_all1, shop1 from jsonb_array_elements(s1->'rows') x where x->>'p' = 'all';
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'bảng tổng: proxy vào dòng px, « Cửa hàng » không tăng, tổng tăng đúng tiền', 'dat',
          shop1 = shop0 and t_all1 - t_all0 = (j->>'total')::numeric + (l->>'total')::numeric
          and (select sum((x->>'amt')::numeric) from jsonb_array_elements(s1->'rows') x where x->>'p' = 'all' and x->>'svc' = 'px') = (r1->>'total')::numeric,
          'ct', jsonb_build_object('shop0', shop0, 'shop1', shop1, 'tong0', t_all0, 'tong1', t_all1)));
  l := admin_rev_list('px', null, 10, null);
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'từng lần trả tiền: lọc px ra 1 gia hạn + 1 thuê mới', 'dat',
          (select count(*) from jsonb_array_elements(l) x where x->>'kind' = 'renew') >= 1 and (select count(*) from jsonb_array_elements(l) x where x->>'kind' = 'new') >= 1
          and not exists (select 1 from jsonb_array_elements(l) x where x->>'svc' <> 'px')));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'ô « Doanh thu tháng này » ở đầu thẻ khớp khung doanh thu', 'dat', (px_admin_state()->>'revenue_month')::bigint = (r1->>'month')::bigint));

  -- admin tự mua thử → không tính doanh thu, chỉ đếm riêng
  perform set_config('request.jwt.claims', '', true); update profiles set balance = balance + 1000000 where id = adm;
  perform set_config('request.jwt.claims', jsonb_build_object('sub', adm, 'role', 'authenticated', 'aal', 'aal2')::text, true);
  perform px_buy('v6', 1, 1, 1, null);
  r2 := px_admin_revenue(6);
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'admin mua thử không tính vào doanh thu, đếm riêng', 'dat',
          r2->>'total' = r1->>'total' and (r2->>'skip_n')::int = (r1->>'skip_n')::int + 1 and (r2->>'skip_amt')::bigint > (r1->>'skip_amt')::bigint));

  -- cộng ngày cho proxy đã nhả ô
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u, hst, 'v6', 's905', 1, 'pxktv126x', 'x', 7, 0, now() - interval '6 hours') returning id into ix;
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u2, hst, 'v6', 's905', 1, 'pxktv126y', 'x', 7, 0, now() + interval '1 day') returning id into iy;
  begin perform px_admin_proxy(ix, 'extend', '{"days":7}'); msg := 'qua'; exception when others then msg := sqlerrm; end;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'ô đã bán cho người khác → không cộng ngày được (UNIT_TAKEN)', 'dat', msg like '%UNIT_TAKEN%', 'ct', msg));
  delete from px_proxies where id = iy;
  begin perform px_admin_proxy(ix, 'extend', '{"days":7}'); msg := 'qua'; exception when others then msg := sqlerrm; end;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'ô còn trống → cộng ngày được', 'dat', msg = 'qua' and (select expires_at from px_proxies where id = ix) > now() + interval '6 days', 'ct', msg));
  insert into px_proxies(user_id, host, kind, unit, share, username, password, days, price, expires_at) values (u, hst, 'v6', 's906', 1, 'pxktv126z', 'x', 7, 0, now() - interval '2 hours') returning id into iz;
  begin perform px_admin_proxy(iz, 'extend', '{"days":1}'); msg := 'qua'; exception when others then msg := sqlerrm; end;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'hết hạn 2 giờ (còn giữ ô) → cộng ngày như cũ', 'dat', msg = 'qua', 'ct', msg));

  select coalesce(jsonb_agg(x), '[]'::jsonb) into fails from jsonb_array_elements(kq) x where not coalesce((x->>'dat')::boolean, false);
  raise exception 'KETQUA %', jsonb_build_object('ok', jsonb_array_length(fails) = 0, 'n', jsonb_array_length(kq), 'fail', fails);
end $t$;
