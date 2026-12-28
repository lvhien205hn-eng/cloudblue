-- =====================================================================================================
-- CloudBlue v125 — KIỂM THỬ (không để lại dấu): cổng _req_gate tách mức CH Play + trigger settings_min_guard.
-- Toàn bộ chạy trong 1 khối DO và kết thúc bằng raise exception 'KETQUA …' → tự ROLLBACK mọi thay đổi tạm.
-- Đọc kết quả trong thông báo lỗi: {"ok": true/false, "fail": [...tên ca hỏng], "cases": [...]}.
-- =====================================================================================================
do $t$
declare
  kq jsonb := '[]'::jsonb;
  fails jsonb := '[]'::jsonb;
  c jsonb;
  blocked boolean;
  msg text;
  v text;
  h jsonb;

  -- danh sách ca cổng: [tên, ua, method, path, mong đợi 'pass'|'block', chuỗi phải có trong câu lỗi]
  g1 jsonb := '[
    ["web 1.245 qua",            "BlueRobloxApp/1.245",              "POST", "/rest/v1/rpc/x",      "pass",  ""],
    ["web 1.244 chặn",           "BlueRobloxApp/1.244",              "POST", "/rest/v1/rpc/x",      "block", "APP_OUTDATED"],
    ["CH Play 1.248 qua",        "BlueRobloxApp/1.248 CBPlay",       "POST", "/rest/v1/rpc/x",      "pass",  ""],
    ["CH Play 1.200 qua (trống)","BlueRobloxApp/1.200 CBPlay",       "POST", "/rest/v1/rpc/x",      "pass",  ""],
    ["PC 1.217 chặn",            "BlueRobloxPC/1.217",               "POST", "/rest/v1/rpc/x",      "block", "cloudblue.vn"],
    ["PC 1.218 qua",             "BlueRobloxPC/1.218",               "POST", "/rest/v1/rpc/x",      "pass",  ""],
    ["trình duyệt qua",          "Mozilla/5.0 (Linux; Android 13)",  "POST", "/rest/v1/rpc/x",      "pass",  ""],
    ["app cũ đọc settings qua",  "BlueRobloxApp/1.100",              "GET",  "/rest/v1/settings",   "pass",  ""],
    ["Dalvik chặn",              "Dalvik/2.1.0 (Linux; Android 12)", "POST", "/rest/v1/rpc/x",      "block", "rất cũ"]
  ]';
  g2 jsonb := '[
    ["CH Play 1.248 < 1.249 chặn", "BlueRobloxApp/1.248 CBPlay", "POST", "/rest/v1/rpc/x", "block", "CH Play"],
    ["CH Play 1.250 qua",          "BlueRobloxApp/1.250 CBPlay", "POST", "/rest/v1/rpc/x", "pass",  ""],
    ["web 1.245 vẫn qua",          "BlueRobloxApp/1.245",        "POST", "/rest/v1/rpc/x", "pass",  ""],
    ["web 1.244 câu cũ",           "BlueRobloxApp/1.244",        "POST", "/rest/v1/rpc/x", "block", "cloudblue.vn"]
  ]';
  grp jsonb;
  gi int;
begin
  -- 0. Có đủ hàm / trigger
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'có _play_live_ver (security definer)', 'dat',
          exists (select 1 from pg_proc where oid = 'public._play_live_ver()'::regprocedure and prosecdef)));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'có _settings_min_guard (security definer)', 'dat',
          exists (select 1 from pg_proc where oid = 'public._settings_min_guard()'::regprocedure and prosecdef)));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'có trigger settings_min_guard', 'dat',
          exists (select 1 from pg_trigger where tgrelid = 'public.settings'::regclass and tgname = 'settings_min_guard' and not tgisinternal)));
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'anon không gọi được _play_live_ver', 'dat',
          not has_function_privilege('anon', 'public._play_live_ver()', 'execute')));

  -- Dữ liệu tạm (sẽ ROLLBACK)
  update public.play_track set data = data || jsonb_build_object('closed',
         coalesce(data->'closed', '{}'::jsonb) || '{"release":"245 (1.245)"}'::jsonb) where id = 1;
  update public.settings set data = (data - 'play_ua_from' - 'min_app_android_held')
         || '{"min_app_pc":"1.218","min_app_play":""}'::jsonb where id = 1;
  update public.settings set data = data || '{"min_app_android":"1.245"}'::jsonb where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', '_play_live_ver đọc 1.245', 'dat', public._play_live_ver() = '1.245'));

  -- 1. Cổng: nhóm 1 (min_app_play trống) rồi nhóm 2 (min_app_play = 1.249)
  for gi in 1 .. 2 loop
    if gi = 1 then grp := g1;
    else
      update public.settings set data = data || '{"min_app_play":"1.249"}'::jsonb where id = 1;
      grp := g2;
    end if;
    for c in select * from jsonb_array_elements(grp) loop
      perform set_config('request.headers', json_build_object('user-agent', c->>1)::text, true);
      perform set_config('request.method', c->>2, true);
      perform set_config('request.path', c->>3, true);
      perform set_config('request.jwt.claims', '{"role":"anon"}', true);
      blocked := false; msg := '';
      begin
        perform public._req_gate();
      exception when others then
        blocked := true; msg := sqlerrm;
      end;
      kq := kq || jsonb_build_array(jsonb_build_object('ten', 'cổng: ' || (c->>0), 'msg', left(msg, 140), 'dat',
              (blocked = (c->>4 = 'block')) and (c->>5 = '' or position(c->>5 in msg) > 0)));
    end loop;
  end loop;
  perform set_config('request.headers', '', true);

  -- 2. Trigger
  -- T1: CH Play cũ 1.245, chưa có play_ua_from → đặt 1.247 bị hạ về 1.245 + ghi held
  update public.settings set data = data || '{"min_app_android":"1.247"}'::jsonb where id = 1;
  select data->>'min_app_android', data->'min_app_android_held' into v, h from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T1 1.247 → giữ 1.245 + held', 'v', v, 'dat',
          v = '1.245' and h->>'want' = '1.247' and h->>'play' = '1.245'));
  -- T2: hạ thấp hơn bản CH Play → giữ đúng số, xoá held
  update public.settings set data = data || '{"min_app_android":"1.240"}'::jsonb where id = 1;
  select data->>'min_app_android', data->'min_app_android_held' into v, h from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T2 1.240 giữ nguyên, bỏ held', 'v', v, 'dat', v = '1.240' and h is null));
  -- T3: CH Play đang phát đã là bản tách riêng (1.248 ≥ play_ua_from 1.248) → không giới hạn
  update public.play_track set data = data || jsonb_build_object('closed', data->'closed' || '{"release":"248 (1.248)"}'::jsonb) where id = 1;
  update public.settings set data = data || '{"play_ua_from":"1.248","min_app_android":"1.250"}'::jsonb where id = 1;
  select data->>'min_app_android', data->'min_app_android_held' into v, h from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T3 CH Play tách riêng → 1.250 giữ nguyên', 'v', v, 'dat', v = '1.250' and h is null));
  -- T4: CH Play đang phát lại là bản cũ 1.245 (< play_ua_from 1.248) → 1.247 bị hạ
  update public.play_track set data = data || jsonb_build_object('closed', data->'closed' || '{"release":"245 (1.245)"}'::jsonb) where id = 1;
  update public.settings set data = data || '{"min_app_android":"1.247"}'::jsonb where id = 1;
  select data->>'min_app_android' into v from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T4 CH Play cũ < play_ua_from → hạ về 1.245', 'v', v, 'dat', v = '1.245'));
  -- T5: chưa biết bản CH Play đang phát → không đụng
  update public.play_track set data = data - 'closed' where id = 1;
  update public.settings set data = data || '{"min_app_android":"1.260"}'::jsonb where id = 1;
  select data->>'min_app_android' into v from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T5 không biết bản CH Play → 1.260 giữ nguyên', 'v', v, 'dat', v = '1.260'));
  -- T6: lưu khoá khác, mức Android không đổi → không đụng (dù CH Play cũ)
  update public.play_track set data = data || '{"closed":{"release":"245 (1.245)"}}'::jsonb where id = 1;
  update public.settings set data = data || '{"x_test_v125":1}'::jsonb where id = 1;
  select data->>'min_app_android' into v from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T6 lưu khoá khác → 1.260 không đổi', 'v', v, 'dat', v = '1.260'));
  -- T7: xoá trống mức Android → cho phép (không ép)
  update public.settings set data = data || '{"min_app_android":""}'::jsonb where id = 1;
  select data->>'min_app_android' into v from public.settings where id = 1;
  kq := kq || jsonb_build_array(jsonb_build_object('ten', 'T7 để trống → trống', 'v', v, 'dat', v = ''));

  select coalesce(jsonb_agg(e->>'ten'), '[]'::jsonb) into fails from jsonb_array_elements(kq) e where not (e->>'dat')::boolean;
  raise exception 'KETQUA %', jsonb_build_object('ok', jsonb_array_length(fails) = 0, 'so_ca', jsonb_array_length(kq), 'fail', fails, 'cases', kq);
end $t$;
