-- =====================================================================================================
-- CloudBlue v120 — BÀI KIỂM (chạy trên prod, KHÔNG để lại gì)
-- -----------------------------------------------------------------------------------------------------
-- Cần chạy SAU cloudblue-v120-cam-nguoi-thu.sql (hoặc nối sau thân file đó, bỏ « commit; »).
-- Mỗi ca nằm trong subtransaction raise P9999 để tự hoàn tác; cuối khối raise exception 'KETQUA …'
-- nên mọi dữ liệu thử đều tự hoàn tác hoàn toàn.
-- KHÔNG đụng tài khoản admin.
-- Đạt khi v = 120, trigger_tester = true, trigger_trial = true và mọi ca là "dung".
-- =====================================================================================================

do $$
declare
  v_uid   uuid;
  v_mail1 text;
  v_mail2 text;
  v_err   text;
  v_ok    boolean;
  r       jsonb := '{}'::jsonb;
begin
  -- 0. Dấu phiên bản & đủ 2 trigger
  r := r || jsonb_build_object(
    'v', (select data->'play_ban_v' from public.settings where id = 1),
    'trigger_tester', exists (
      select 1 from pg_trigger
       where tgrelid = 'public.play_testers'::regclass
         and tgname = 'zz_play_tester_ban'
         and not tgisinternal
    ),
    'trigger_trial', exists (
      select 1 from pg_trigger
       where tgrelid = 'public.play_trials'::regclass
         and tgname = 'zz_play_trial_ban'
         and not tgisinternal
    )
  );

  -- Chọn 1 user thật không phải admin (ưu tiên người chưa có dòng trong play_testers / play_tester_bans)
  select p.id into v_uid
    from public.profiles p
   where coalesce(p.role, '') <> 'admin'
     and not exists (select 1 from public.play_testers t where t.user_id = p.id)
     and not exists (select 1 from public.play_tester_bans b where b.user_id = p.id)
   order by p.id
   limit 1;

  if v_uid is null then
    select p.id into v_uid
      from public.profiles p
     where coalesce(p.role, '') <> 'admin'
     order by p.id
     limit 1;
  end if;

  if v_uid is null then
    r := r || '{"a_ban_insert_review":"bo_qua","b_ban_update_pending":"bo_qua","c_ban_doi_gmail_removed":"bo_qua","d_khong_ban_insert_review":"bo_qua","e_ban_play_trials":"bo_qua"}'::jsonb;
    raise exception 'KETQUA %', r;
  end if;

  v_mail1 := 'v120-test-1-' || replace(v_uid::text, '-', '') || '@example.com';
  v_mail2 := 'v120-test-2-' || replace(v_uid::text, '-', '') || '@example.com';

  -- a) Bị cấm + insert status = 'review' → phải báo PT_BANNED
  v_err := null;
  begin
    delete from public.play_testers where user_id = v_uid;
    insert into public.play_tester_bans(user_id, note) values (v_uid, 'kiem thu v120')
      on conflict (user_id) do update set note = excluded.note;
    begin
      insert into public.play_testers(user_id, gmail, status) values (v_uid, v_mail1, 'review');
    exception when others then
      v_err := sqlerrm;
    end;
    raise exception using errcode = 'P9999', message = 'UNDO_CASE';
  exception when sqlstate 'P9999' then null;
  end;
  if coalesce(v_err, '') like '%PT_BANNED%' then
    r := r || '{"a_ban_insert_review":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('a_ban_insert_review', 'SAI: err=' || coalesce(v_err, 'null'));
  end if;

  -- b) Đang removed + bị cấm, update sang pending → phải báo PT_BANNED
  v_err := null;
  begin
    delete from public.play_testers where user_id = v_uid;
    delete from public.play_tester_bans where user_id = v_uid;
    insert into public.play_testers(user_id, gmail, status) values (v_uid, v_mail1, 'removed');
    insert into public.play_tester_bans(user_id, note) values (v_uid, 'kiem thu v120');
    begin
      update public.play_testers set status = 'pending' where user_id = v_uid;
    exception when others then
      v_err := sqlerrm;
    end;
    raise exception using errcode = 'P9999', message = 'UNDO_CASE';
  exception when sqlstate 'P9999' then null;
  end;
  if coalesce(v_err, '') like '%PT_BANNED%' then
    r := r || '{"b_ban_update_pending":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('b_ban_update_pending', 'SAI: err=' || coalesce(v_err, 'null'));
  end if;

  -- c) Bị cấm, đổi gmail nhưng vẫn removed → được
  v_ok := false;
  v_err := null;
  begin
    delete from public.play_testers where user_id = v_uid;
    delete from public.play_tester_bans where user_id = v_uid;
    insert into public.play_testers(user_id, gmail, status) values (v_uid, v_mail1, 'removed');
    insert into public.play_tester_bans(user_id, note) values (v_uid, 'kiem thu v120');
    begin
      update public.play_testers set gmail = v_mail2 where user_id = v_uid;
      v_ok := true;
    exception when others then
      v_err := sqlerrm;
    end;
    raise exception using errcode = 'P9999', message = 'UNDO_CASE';
  exception when sqlstate 'P9999' then null;
  end;
  if v_ok and v_err is null then
    r := r || '{"c_ban_doi_gmail_removed":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('c_ban_doi_gmail_removed', 'SAI: err=' || coalesce(v_err, 'null'));
  end if;

  -- d) Không bị cấm, insert review → được
  v_ok := false;
  v_err := null;
  begin
    delete from public.play_testers where user_id = v_uid;
    delete from public.play_tester_bans where user_id = v_uid;
    begin
      insert into public.play_testers(user_id, gmail, status) values (v_uid, v_mail1, 'review');
      v_ok := true;
    exception when others then
      v_err := sqlerrm;
    end;
    raise exception using errcode = 'P9999', message = 'UNDO_CASE';
  exception when sqlstate 'P9999' then null;
  end;
  if v_ok and v_err is null then
    r := r || '{"d_khong_ban_insert_review":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('d_khong_ban_insert_review', 'SAI: err=' || coalesce(v_err, 'null'));
  end if;

  -- e) Bị cấm, insert play_trials → phải báo TRIAL_USED
  v_err := null;
  begin
    insert into public.play_tester_bans(user_id, note) values (v_uid, 'kiem thu v120')
      on conflict (user_id) do update set note = excluded.note;
    begin
      insert into public.play_trials(user_id, dev)
      values (v_uid, 'a-00000000000000000000000000000120');
    exception when others then
      v_err := sqlerrm;
    end;
    raise exception using errcode = 'P9999', message = 'UNDO_CASE';
  exception when sqlstate 'P9999' then null;
  end;
  if coalesce(v_err, '') like '%TRIAL_USED%' then
    r := r || '{"e_ban_play_trials":"dung"}'::jsonb;
  else
    r := r || jsonb_build_object('e_ban_play_trials', 'SAI: err=' || coalesce(v_err, 'null'));
  end if;

  raise exception 'KETQUA %', r;   -- luôn báo lỗi để mọi thay đổi trong bài kiểm tự hoàn tác
end
$$;
