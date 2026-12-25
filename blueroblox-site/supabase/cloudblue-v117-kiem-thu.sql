-- =====================================================================================================
-- CloudBlue v117 — BÀI KIỂM (chạy trên prod, KHÔNG để lại gì)
-- -----------------------------------------------------------------------------------------------------
-- Cần chạy SAU cloudblue-v117-chan-chia-se-dung-thu-ch-play.sql (hoặc nối sau thân file đó, bỏ « commit; »).
-- Cả khối kết thúc bằng raise exception 'KETQUA …' → mọi dòng thêm thử (play_trials, cloud_phone_shares,
-- công tắc settings) tự hoàn tác; kết quả nằm trong thông báo lỗi. Không đụng cloud_phones.
-- Đạt khi mọi ô là "chan" / "duoc" đúng như ghi chú, không có "LOT" / "SAI" / "THIEU".
--
-- Đọc trạng thái sau khi chạy thật:
--   select data->'play_share_v' v, data->'play_share' sw from public.settings where id = 1;   -- v = 117
--   select tgname from pg_trigger where tgrelid = 'public.cloud_phone_shares'::regclass and not tgisinternal;
-- =====================================================================================================

do $$
declare
  a   public.cloud_phones;
  b   public.cloud_phones;
  c   public.cloud_phones;
  r   jsonb := '{}'::jsonb;
  ok  boolean;
  msg text;
begin
  -- máy A (giả làm máy dùng thử), máy B (máy thường), máy C (máy mới sau đổi máy, có replaces)
  select * into a from public.cloud_phones
   where status in ('active', 'pending') and replaces is null
   order by created_at desc limit 1;
  if a.id is null then
    raise exception 'KETQUA %', jsonb_build_object('loi', 'THIEU may A');
  end if;
  select * into b from public.cloud_phones
   where status in ('active', 'pending') and replaces is null and id <> a.id
   order by created_at desc limit 1;
  select * into c from public.cloud_phones
   where replaces is not null and id <> a.id and replaces <> a.id
     and (b.id is null or (id <> b.id and replaces <> b.id))
   order by created_at desc limit 1;

  r := r || jsonb_build_object('trigger', exists (select 1 from pg_trigger
          where tgrelid = 'public.cloud_phone_shares'::regclass and tgname = 'zz_play_share_guard' and not tgisinternal));
  r := r || jsonb_build_object('sw_truoc', coalesce((select jsonb_typeof(data->'play_share') from public.settings where id = 1), 'thieu'));

  insert into public.play_trials(user_id, dev, phone_id) values (a.user_id, 'a-' || repeat('0', 32), a.id);

  -- a) máy dùng thử: mã chia sẻ → CHẶN
  begin
    insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (a.id, a.user_id, 'share', public._share_code());
    r := r || '{"a_share":"LOT"}';
  exception when others then
    r := r || jsonb_build_object('a_share', case when sqlerrm like '%PLAY_FREE_NO_SHARE%' then 'chan' else 'SAI: ' || left(sqlerrm, 80) end);
  end;
  -- a) máy dùng thử: mã chuyển nhượng → CHẶN
  begin
    insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (a.id, a.user_id, 'transfer', public._share_code());
    r := r || '{"a_transfer":"LOT"}';
  exception when others then
    r := r || jsonb_build_object('a_transfer', case when sqlerrm like '%PLAY_FREE_NO_SHARE%' then 'chan' else 'SAI: ' || left(sqlerrm, 80) end);
  end;

  -- b) máy thường → ĐƯỢC
  if b.id is null then
    r := r || '{"b_thuong":"bo_qua"}';
  else
    begin
      insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (b.id, b.user_id, 'share', public._share_code());
      r := r || '{"b_thuong":"duoc"}';
    exception when others then
      r := r || jsonb_build_object('b_thuong', 'SAI: ' || left(sqlerrm, 80));
    end;
  end if;

  -- c) máy mới sau đổi máy, máy cũ là máy dùng thử → CHẶN
  if c.id is null then
    r := r || '{"c_doi_may":"bo_qua"}';
  else
    insert into public.play_trials(user_id, dev, phone_id) values (c.user_id, 'a-' || repeat('0', 32), c.replaces);
    begin
      insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (c.id, c.user_id, 'share', public._share_code());
      r := r || '{"c_doi_may":"LOT"}';
    exception when others then
      r := r || jsonb_build_object('c_doi_may', case when sqlerrm like '%PLAY_FREE_NO_SHARE%' then 'chan' else 'SAI: ' || left(sqlerrm, 80) end);
    end;
  end if;

  -- e) công tắc là chuỗi "true" (không phải boolean) → vẫn CHẶN
  update public.settings set data = coalesce(data, '{}'::jsonb) || '{"play_share": "true"}'::jsonb where id = 1;
  begin
    insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (a.id, a.user_id, 'share', public._share_code());
    r := r || '{"e_chuoi_true":"LOT"}';
  exception when others then
    r := r || jsonb_build_object('e_chuoi_true', case when sqlerrm like '%PLAY_FREE_NO_SHARE%' then 'chan' else 'SAI: ' || left(sqlerrm, 80) end);
  end;

  -- f) công tắc false → CHẶN
  update public.settings set data = data || '{"play_share": false}'::jsonb where id = 1;
  begin
    insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (a.id, a.user_id, 'transfer', public._share_code());
    r := r || '{"f_false":"LOT"}';
  exception when others then
    r := r || jsonb_build_object('f_false', case when sqlerrm like '%PLAY_FREE_NO_SHARE%' then 'chan' else 'SAI: ' || left(sqlerrm, 80) end);
  end;

  -- d) công tắc true (lên chính thức) → ĐƯỢC
  update public.settings set data = data || '{"play_share": true}'::jsonb where id = 1;
  begin
    insert into public.cloud_phone_shares(phone_id, owner_id, kind, code) values (a.id, a.user_id, 'share', public._share_code());
    r := r || '{"d_bat":"duoc"}';
  exception when others then
    r := r || jsonb_build_object('d_bat', 'SAI: ' || left(sqlerrm, 80));
  end;

  raise exception 'KETQUA %', r;   -- luôn báo lỗi để mọi thay đổi trong bài kiểm tự hoàn tác
end
$$;
