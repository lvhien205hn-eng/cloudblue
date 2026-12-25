-- v122 · 26/12/2026 (#69) — CHỐNG DÒ MÃ CHIA SẺ / CHUYỂN NHƯỢNG ĐIỆN THOẠI ĐÁM MÂY
-- Trước: cp_share_claim không giới hạn số lần thử → kẻ xấu gọi liên tục để dò mã chuyển nhượng (mã 8 ký tự) rồi chiếm máy của khách khác.
-- (pc_share_claim của VPS đã có giới hạn từ v74.)
-- Sau: mỗi tài khoản tối đa 12 lần nhập mã / 10 phút (quá → SLOW_DOWN). Nhập SAI mã KHÔNG ném lỗi (ném lỗi thì giao dịch hoàn tác luôn
-- cả bộ đếm → dò mãi không bị chặn) mà trả về đúng nội dung lỗi cũ {"code":"P0001","message":"BAD_CODE"} với mã HTTP 400
-- (PostgREST response.status) → web / app Android / app PC bản cũ vẫn hiểu là lỗi BAD_CODE như trước, còn bộ đếm thì được lưu.
-- Đã thử trên prod bằng hàm tạm: HTTP 400 + nội dung lỗi y hệt, dòng ghi trong hàm vẫn còn sau khi trả về.

create or replace function public._cp_share_bad()
 returns json
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
begin
  perform set_config('response.status', '400', true);
  return json_build_object('code', 'P0001', 'message', 'BAD_CODE', 'details', null, 'hint', null);
end $function$;
revoke all on function public._cp_share_bad() from public, anon, authenticated;

CREATE OR REPLACE FUNCTION public.cp_share_claim(p_code text)
 RETURNS json
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare s cloud_phone_shares; m cloud_phones; me profiles;
begin
  perform _app_gate();
  select * into me from profiles where id = auth.uid();
  if not found then raise exception 'NOT_LOGGED_IN'; end if;
  if me.locked then raise exception 'LOCKED'; end if;
  if not _pc_rl('cpshc:' || me.id::text, 12, 600) then raise exception 'SLOW_DOWN'; end if;      -- v122 (#69): chống dò mã chia sẻ / chuyển nhượng (12 lượt / 10 phút / tài khoản)
  select * into s from cloud_phone_shares where code = upper(trim(p_code)) for update;
  if not found or s.revoked then return _cp_share_bad(); end if;
  if s.grantee_id is not null then raise exception 'CODE_USED'; end if;
  if s.kind = 'share' and s.expires_at is not null and s.expires_at <= now() then return _cp_share_bad(); end if;
  select * into m from cloud_phones where id = s.phone_id for update;
  if not found or m.status not in ('active', 'pending') or m.user_id <> s.owner_id then return _cp_share_bad(); end if;
  if m.user_id = me.id then raise exception 'OWN_PHONE'; end if;
  if s.kind = 'share' then
    if exists (select 1 from cloud_phone_shares x where x.phone_id = m.id and x.grantee_id = me.id and _share_live(x)) then raise exception 'ALREADY_SHARED'; end if;
    update cloud_phone_shares set grantee_id = me.id, claimed_at = now() where id = s.id;
  else
    update cloud_phone_shares set grantee_id = me.id, claimed_at = now() where id = s.id;
    update cloud_phone_shares set revoked = true where phone_id = m.id and id <> s.id and not revoked;   -- chủ mới: huỷ hết chia sẻ cũ
    update cloud_phones set user_id = me.id, updated_at = now() where id = m.id;
  end if;
  return json_build_object('phone_id', m.id, 'name', m.name, 'kind', s.kind);
end $function$;

notify pgrst, 'reload schema';
