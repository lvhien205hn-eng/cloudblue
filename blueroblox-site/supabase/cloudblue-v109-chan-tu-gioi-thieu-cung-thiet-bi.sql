-- =====================================================================================================
-- CloudBlue v109 (18/12/2026) — #287 · Lỗ hổng hoa hồng giới thiệu: tự giới thiệu bằng tài khoản phụ CÙNG THIẾT BỊ
--
-- Lỗ hổng: _ref_pay chỉ chặn "tự giới thiệu chính tài khoản mình" (ref_by = id). Một người tạo nhiều tài khoản
--   trên cùng 1 máy, đặt tài khoản chính làm người giới thiệu → mỗi lần tài khoản phụ mua, tài khoản chính
--   nhận 25% hoa hồng. Bắt được: bonlewws + 3 tài khoản phụ banbanhmi / nembeo / caubebanbanhmi
--   (chung dấu thiết bị dev:a-e58bc3fb…, dev:2bf9d14b…) ăn 223.500đ.
--
-- Sửa:
--   1. _ref_pay: KHÔNG trả hoa hồng khi người giới thiệu và người được giới thiệu từng dùng CHUNG dấu thiết bị
--      (user_ips.ip 'dev:%'); ghi cảnh báo sec_alerts 'ref_same_device'. (Không chặn theo IP vì nhà mạng dùng chung IP.)
--   2. Xử lý tài khoản hưởng lợi bonlewws: KHOÁ + thu lại 223.500đ hoa hồng gian lận (số dư còn nguyên, chưa tiêu),
--      ghi ban_log. Khoá là đảo lại được (admin mở khoá + cộng lại số dư nếu cần).
--   3. KHÔNG đụng 3 tài khoản phụ (họ trả tiền thật cho 2 máy PC đang chạy tới 21/12) — chờ chủ shop quyết.
-- Chạy lại nhiều lần được.  -- run109
-- =====================================================================================================
begin;

do $mig$
declare d text; old_s text := 'if not found or r.locked then return 0; end if;';
begin
  d := pg_get_functiondef('public._ref_pay'::regproc);
  if position('v109' in d) = 0 then
    if (length(d) - length(replace(d, old_s, ''))) / length(old_s) <> 1 then
      raise exception 'v109: không tìm thấy đúng 1 chỗ chèn trong _ref_pay';
    end if;
    d := replace(d, old_s, old_s || E'\r\n' ||
'  if exists (select 1 from user_ips a join user_ips b on b.ip = a.ip
              where a.user_id = r.id and b.user_id = me.id and a.ip like ''dev:%'') then          -- v109: chung thiết bị → không trả hoa hồng
    begin
      insert into sec_alerts(level, kind, user_id, msg, key)
      values (''warn'', ''ref_same_device'', r.id,
              ''🚫 Chặn hoa hồng giới thiệu: '' || coalesce(r.username, ''?'') || '' và '' || coalesce(me.username, ''?'') || '' dùng CHUNG thiết bị (nghi tự giới thiệu)'',
              ''refdev:'' || r.id || '':'' || me.id)
      on conflict (key) do nothing;
    exception when others then null;
    end;
    return 0;
  end if;');
    execute d;
  end if;
end $mig$;

-- Xử lý tài khoản hưởng lợi (chỉ chạy 1 lần: còn chưa khoá)
do $act$
declare p profiles; v_claw bigint;
begin
  select * into p from profiles where username = 'bonlewws' for update;
  if found and not p.locked then
    v_claw := least(coalesce(p.balance, 0), 223500);
    perform set_config('cb.via', 'admin_ref_abuse_v109', true);
    update profiles set locked = true, balance = balance - v_claw where id = p.id;
    insert into ban_log(user_id, username, email, action, reason, detail)
    values (p.id, p.username, p.email, 'lock',
            'Tự giới thiệu bằng 3 tài khoản phụ cùng thiết bị (banbanhmi, nembeo, caubebanbanhmi) để ăn hoa hồng 25%',
            jsonb_build_object('v', 109, 'balance_before', p.balance, 'clawback', v_claw, 'ref_earned', p.ref_earned,
                               'shared_devices', jsonb_build_array('dev:a-e58bc3fb1d668034eb52564559e6d77a', 'dev:2bf9d14b-f870-4fbb-80f1-1546eee9390b')));
  end if;
end $act$;

update public.settings set data = jsonb_set(coalesce(data, '{}'::jsonb), '{ref_dev_guard_v}', '109'::jsonb) where id = 1;
commit;
notify pgrst, 'reload schema';

-- Kiểm:
--   select position('v109' in pg_get_functiondef('public._ref_pay'::regproc)) > 0;
--   select username, locked, balance from profiles where username = 'bonlewws';   -- locked = true, balance = 0
--   select * from ban_log where username = 'bonlewws' order by at desc limit 1;
