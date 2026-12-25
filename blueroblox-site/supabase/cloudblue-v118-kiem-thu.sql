-- =====================================================================================================
-- CloudBlue v118 — BÀI KIỂM (chạy trên prod, KHÔNG để lại gì)
-- -----------------------------------------------------------------------------------------------------
-- Cần chạy SAU cloudblue-v118-qua-dung-thu-can-du-buoc.sql (hoặc nối sau thân file đó, bỏ « commit; »).
-- Cả khối kết thúc bằng raise exception 'KETQUA …' → mọi dòng thêm / sửa thử (play_testers, play_trials,
-- settings, mở khoá cloud_phones) tự hoàn tác hoàn toàn; kết quả nằm trong thông báo lỗi.
-- KHÔNG insert vào cloud_phones.
-- Đạt khi mọi ca là "chan" / "duoc" / "dung" (hoặc "bo_qua" ở f_mo_khoa nếu không có máy đang khoá),
-- không có "LOT" / "SAI" / "THIEU".
--
-- Đọc trạng thái sau khi chạy thật:
--   select tgrelid::regclass tbl, tgname from pg_trigger
--    where tgname in ('zz_play_trial_steps', 'zz_play_trial_unlock') and not tgisinternal;
--   select data->'play_trial_steps_v' v, data->'play_trial'->'need_joined' sw from public.settings where id = 1; -- v = 118
--   select count(*) from public.cloud_phones where locked and lock_reason like 'Quà dùng thử CH Play:%';
-- =====================================================================================================

do $$
declare
  u1       uuid;
  u2       uuid;
  u3       uuid;
  f_uid    uuid;
  f_pid    uuid;
  f_locked boolean;
  st2      jsonb;
  st3      jsonb;
  r        jsonb := '{}'::jsonb;
begin
  -- Trạng thái trigger & dấu phiên bản
  r := r || jsonb_build_object(
    'trigger_steps', exists (select 1 from pg_trigger
      where tgrelid = 'public.play_trials'::regclass and tgname = 'zz_play_trial_steps' and not tgisinternal),
    'trigger_unlock', exists (select 1 from pg_trigger
      where tgrelid = 'public.play_testers'::regclass and tgname = 'zz_play_trial_unlock' and not tgisinternal),
    'v', (select data->'play_trial_steps_v' from public.settings where id = 1)
  );

  -- Chọn 3 người dùng thật (không phải admin) CHƯA có dòng play_testers và CHƯA có dòng play_trials
  select p.id into u1
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
     and not exists (select 1 from public.play_testers pt where pt.user_id = p.id)
     and not exists (select 1 from public.play_trials tr where tr.user_id = p.id)
   order by p.id
   limit 1;

  select p.id into u2
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
     and p.id <> u1
     and not exists (select 1 from public.play_testers pt where pt.user_id = p.id)
     and not exists (select 1 from public.play_trials tr where tr.user_id = p.id)
   order by p.id
   limit 1;

  select p.id into u3
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
     and p.id not in (u1, u2)
     and not exists (select 1 from public.play_testers pt where pt.user_id = p.id)
     and not exists (select 1 from public.play_trials tr where tr.user_id = p.id)
   order by p.id
   limit 1;

  if u1 is null or u2 is null or u3 is null then
    raise exception 'KETQUA %', jsonb_build_object('loi', 'THIEU user thu (can 3 profiles chua co play_testers va play_trials)');
  end if;

  -- a) U1 không có dòng play_testers → CHẶN, SQLERRM chứa PT_NEED_STEPS
  perform set_config('request.jwt.claims', json_build_object('sub', u1, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u1::text, true);
  begin
    insert into public.play_trials(user_id, dev, phone_id) values (u1, 'a-' || repeat('1', 32), null);
    r := r || '{"a_khong_dang_ky":"LOT"}'::jsonb;
  exception when others then
    r := r || jsonb_build_object('a_khong_dang_ky',
      case when sqlerrm like '%PT_NEED_STEPS%' then 'chan' else 'SAI: ' || left(sqlerrm, 100) end);
  end;

  -- b) U2 có play_testers status = 'added' → CHẶN
  insert into public.play_testers(user_id, gmail, status, added_at)
  values (u2, 'pt118.u2@example.com', 'added', now());
  perform set_config('request.jwt.claims', json_build_object('sub', u2, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u2::text, true);
  begin
    insert into public.play_trials(user_id, dev, phone_id) values (u2, 'a-' || repeat('2', 32), null);
    r := r || '{"b_added":"LOT"}'::jsonb;
  exception when others then
    r := r || jsonb_build_object('b_added',
      case when sqlerrm like '%PT_NEED_STEPS%' then 'chan' else 'SAI: ' || left(sqlerrm, 100) end);
  end;

  -- c) U3 có play_testers status = 'joined' → ĐƯỢC
  insert into public.play_testers(user_id, gmail, status, added_at, joined_at)
  values (u3, 'pt118.u3@example.com', 'joined', now(), now());
  perform set_config('request.jwt.claims', json_build_object('sub', u3, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u3::text, true);
  begin
    insert into public.play_trials(user_id, dev, phone_id) values (u3, 'a-' || repeat('3', 32), null);
    r := r || '{"c_joined":"duoc"}'::jsonb;
  exception when others then
    r := r || jsonb_build_object('c_joined', 'SAI: ' || left(sqlerrm, 100));
  end;

  -- d) Tắt điều kiện (need_joined = false) → U1 nhận ĐƯỢC, rồi đặt lại need_joined = true
  update public.settings
     set data = jsonb_set(data, '{play_trial,need_joined}', 'false'::jsonb)
   where id = 1;
  perform set_config('request.jwt.claims', json_build_object('sub', u1, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u1::text, true);
  begin
    insert into public.play_trials(user_id, dev, phone_id) values (u1, 'a-' || repeat('1', 32), null);
    r := r || '{"d_tat_dieu_kien":"duoc"}'::jsonb;
  exception when others then
    r := r || jsonb_build_object('d_tat_dieu_kien', 'SAI: ' || left(sqlerrm, 100));
  end;
  update public.settings
     set data = jsonb_set(data, '{play_trial,need_joined}', 'true'::jsonb)
   where id = 1;

  -- e) play_trial_status(): U2 (added) → steps_ok=false, tester='added', note có '3. Tôi đã tham gia'; U3 (joined) → steps_ok=true
  perform set_config('request.jwt.claims', json_build_object('sub', u2, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u2::text, true);
  st2 := public.play_trial_status();

  perform set_config('request.jwt.claims', json_build_object('sub', u3, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u3::text, true);
  st3 := public.play_trial_status();

  if st2->'steps_ok' = 'false'::jsonb
     and st2->'me'->'steps_ok' = 'false'::jsonb
     and coalesce(st2->'me'->>'tester', '') = 'added'
     and coalesce(st2->>'note', '') like '%3. Tôi đã tham gia%'
     and st3->'steps_ok' = 'true'::jsonb
     and st3->'me'->'steps_ok' = 'true'::jsonb
     and coalesce(st3->'me'->>'tester', '') = 'joined' then
    r := r || '{"e_status_note":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('e_status_note',
      'SAI: u2=' || coalesce(st2->>'steps_ok', 'null') || '/' || coalesce(st2->'me'->>'tester', '')
      || ' u3=' || coalesce(st3->>'steps_ok', 'null'));
  end if;

  -- f) Tự mở khoá máy thật đang khoá dấu 'Quà dùng thử CH Play:' khi khách chuyển sang 'joined'
  select t.user_id, c.id into f_uid, f_pid
    from public.play_trials t
    join public.cloud_phones c on c.id = t.phone_id
   where c.locked
     and c.lock_reason like 'Quà dùng thử CH Play:%'
   limit 1;

  if f_pid is null then
    r := r || '{"f_mo_khoa":"bo_qua"}'::jsonb;
  else
    if exists (select 1 from public.play_testers where user_id = f_uid) then
      update public.play_testers
         set status = 'joined', joined_at = now(), updated_at = now()
       where user_id = f_uid;
    else
      insert into public.play_testers(user_id, gmail, status, added_at)
      values (f_uid, 'pt118.unlock@example.com', 'added', now());
      update public.play_testers
         set status = 'joined', joined_at = now(), updated_at = now()
       where user_id = f_uid;
    end if;
    select c.locked into f_locked from public.cloud_phones c where c.id = f_pid;
    if not coalesce(f_locked, true) then
      r := r || '{"f_mo_khoa":"dung"}'::jsonb;
    else
      r := r || '{"f_mo_khoa":"SAI: may van locked"}'::jsonb;
    end if;
  end if;

  -- g) need_joined = chuỗi '"false"' (không phải boolean) → vẫn CHẶN
  update public.settings
     set data = jsonb_set(data, '{play_trial,need_joined}', '"false"'::jsonb)
   where id = 1;
  perform set_config('request.jwt.claims', json_build_object('sub', u2, 'role', 'authenticated')::text, true);
  perform set_config('request.jwt.claim.sub', u2::text, true);
  begin
    insert into public.play_trials(user_id, dev, phone_id) values (u2, 'a-' || repeat('4', 32), null);
    r := r || '{"g_cfg_chuoi":"LOT"}'::jsonb;
  exception when others then
    r := r || jsonb_build_object('g_cfg_chuoi',
      case when sqlerrm like '%PT_NEED_STEPS%' then 'chan' else 'SAI: ' || left(sqlerrm, 100) end);
  end;

  raise exception 'KETQUA %', r;   -- luôn báo lỗi để mọi thay đổi trong bài kiểm tự hoàn tác
end
$$;
