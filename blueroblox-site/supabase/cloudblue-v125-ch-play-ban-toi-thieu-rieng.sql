-- =====================================================================================================
-- CloudBlue v125 (28/12/2026) — App CH Play có « bản tối thiểu » RIÊNG + chốt không cho khoá nhầm app CH Play (#106)
-- -----------------------------------------------------------------------------------------------------
-- Sự cố 28/12: admin › 📲 Ứng dụng › « Lấy bản mới nhất » điền số APK web (1.247) vào « Android tối thiểu »
-- (settings.data.min_app_android). Mức này áp CHUNG cho app CH Play (cổng _req_gate chỉ đọc UA BlueRobloxApp/x.y,
-- app cũng tự so min_app_android) → app CH Play đang phát 1.245 bị « Bắt buộc cập nhật » mà CH Play không có bản mới.
--
-- Từ bản app mới: bản CH Play gửi UA `BlueRobloxApp/<số> CBPlay` và tự đọc settings.data.min_app_play.
--   1. _play_live_ver(): số bản CH Play đang phát (play_track.data.closed.release « 245 (1.245) » → 1.245; máy theo dõi ghi mỗi giờ).
--   2. _req_gate(): UA có CBPlay → so với min_app_play (trống = không ép); còn lại giữ nguyên như cũ.
--   3. Trigger settings_min_guard: chừng nào bản CH Play đang phát còn là bản CŨ (chưa gửi CBPlay, tức nhỏ hơn
--      settings.data.play_ua_from hoặc chưa đặt play_ua_from) thì min_app_android KHÔNG được cao hơn bản CH Play đang phát
--      → tự hạ về số đó + ghi data.min_app_android_held = {want, play, at} để admin thấy lý do.
--      Mọi lỗi trong trigger → giữ nguyên dữ liệu admin lưu (không bao giờ làm hỏng việc lưu cài đặt).
--   4. Áp chốt 1 lần cho dòng settings hiện tại.
-- Sau khi bản CH Play đầu tiên có CBPlay được Google duyệt: đặt settings.data.play_ua_from = số bản đó → hết giới hạn.
--
-- Chạy: Supabase › SQL Editor (chạy lại nhiều lần an toàn). Kiểm: cloudblue-v125-kiem-thu.sql (không để lại dấu).
-- Gỡ chốt: drop trigger if exists settings_min_guard on public.settings;
-- =====================================================================================================

begin;

-- 1. Bản CH Play đang phát (null = chưa biết) ------------------------------------------------------------
create or replace function public._play_live_ver()
 returns text
 language sql
 stable
 security definer
 set search_path to 'public'
as $function$
  select (regexp_match(coalesce(t.data->'closed'->>'release', ''), '\(([0-9]{1,9}(\.[0-9]{1,9}){1,5})\)'))[1]
    from public.play_track t
   where t.id = 1
$function$;

revoke all on function public._play_live_ver() from public, anon, authenticated;

-- 2. Cổng trước mọi yêu cầu Data API: thêm mức riêng cho app CH Play ---------------------------------------
create or replace function public._req_gate()
 returns void
 language plpgsql
 stable security definer
 set search_path to 'public'
as $function$
-- Cổng chạy TRƯỚC MỌI yêu cầu Data API (pgrst.db_pre_request) và trong các hàm của khách (_app_gate).
-- App PC (BlueRobloxPC/x.y) / Android (BlueRobloxApp/x.y) thấp hơn mức admin đặt → APP_OUTDATED.
-- v125: app CH Play (BlueRobloxApp/x.y CBPlay) so với min_app_play riêng (trống = không ép).
-- App Android RẤT cũ (chưa gửi tên app: Dalvik / okhttp) → coi là app cũ. Trình duyệt, máy chủ, công cụ admin: cho qua.
-- Lỗi bất ngờ trong cổng → CHO QUA (cổng không bao giờ được làm sập web).
declare ua text; m text[]; v_min text; v_now text; v_play boolean := false;
begin
  begin
    ua := coalesce(nullif(current_setting('request.headers', true), '')::json->>'user-agent', '');
    if ua = '' then return; end if;
    if upper(coalesce(current_setting('request.method', true), '')) = 'GET'
       and coalesce(current_setting('request.path', true), '') ~ '(^|/)settings/?$' then
      return;                                                   -- app cũ vẫn đọc được bản tối thiểu → hiện hộp Bắt buộc cập nhật
    end if;
    m := regexp_match(ua, '(BlueRobloxPC|BlueRobloxApp)/([0-9]+(\.[0-9]+)*)');
    if m is not null then
      v_play := m[1] = 'BlueRobloxApp' and ua ~ '(^|\s)CBPlay(\s|$)';
      select nullif(trim(data->>case when m[1] = 'BlueRobloxPC' then 'min_app_pc'
                                     when v_play then 'min_app_play'
                                     else 'min_app_android' end), '') into v_min
        from settings where id = 1;
      if v_min is null or not _ver_lt(m[2], v_min) then return; end if;
      v_now := m[2];
    elsif ua ~* '^(Dalvik/|okhttp/)' and coalesce(_jwt_role(), 'anon') in ('anon', 'authenticated') then
      select nullif(trim(data->>'min_app_android'), '') into v_min from settings where id = 1;
      if v_min is null then return; end if;
      v_now := 'rất cũ';
    else
      return;
    end if;
  exception when others then
    return;
  end;
  if v_play then
    raise exception 'APP_OUTDATED: Ứng dụng đã cũ (bản %) — hãy mở CH Play và cập nhật bản mới nhất %', v_now, v_min;
  end if;
  raise exception 'APP_OUTDATED: Ứng dụng đã cũ (bản %) — hãy cập nhật bản mới nhất % tại cloudblue.vn', v_now, v_min;
end $function$;

-- 3. Chốt: không để « Android tối thiểu » khoá app CH Play bản cũ ------------------------------------------
create or replace function public._settings_min_guard()
 returns trigger
 language plpgsql
 security definer
 set search_path to 'public'
as $function$
declare v_new text; v_old text; v_pv text; v_from text; v_data jsonb;
begin
  begin
    v_new := nullif(trim(NEW.data->>'min_app_android'), '');
    if v_new is null then return NEW; end if;
    if TG_OP = 'UPDATE' then
      v_old := nullif(trim(OLD.data->>'min_app_android'), '');
      if v_old is not null and v_old = v_new then return NEW; end if;        -- không đổi mức → không đụng
    end if;
    v_pv := public._play_live_ver();
    if v_pv is null then return NEW; end if;                                  -- chưa biết bản CH Play đang phát
    v_from := nullif(trim(NEW.data->>'play_ua_from'), '');
    if v_from is not null and not public._ver_lt(v_pv, v_from) then return NEW; end if;   -- CH Play đang phát đã là bản tách riêng
    if public._ver_lt(v_pv, v_new) then
      v_data := NEW.data || jsonb_build_object('min_app_android', v_pv,
                  'min_app_android_held', jsonb_build_object('want', v_new, 'play', v_pv, 'at', now()));
    elsif NEW.data ? 'min_app_android_held' then
      v_data := NEW.data - 'min_app_android_held';
    else
      return NEW;
    end if;
    NEW.data := v_data;
  exception when others then
    return NEW;
  end;
  return NEW;
end $function$;

revoke all on function public._settings_min_guard() from public, anon, authenticated;

drop trigger if exists settings_min_guard on public.settings;
create trigger settings_min_guard
  before insert or update on public.settings
  for each row execute function public._settings_min_guard();

-- 4. Áp chốt 1 lần cho dòng hiện tại (đang cao hơn bản CH Play cũ → hạ + ghi lý do) -------------------------
do $do$
declare v text; f text; pv text;
begin
  select nullif(trim(data->>'min_app_android'), ''), nullif(trim(data->>'play_ua_from'), '') into v, f
    from public.settings where id = 1;
  pv := public._play_live_ver();
  if v is not null and pv is not null and (f is null or public._ver_lt(pv, f)) and public._ver_lt(pv, v) then
    update public.settings set data = data || jsonb_build_object('min_app_android', pv) where id = 1;
    update public.settings set data = data || jsonb_build_object('min_app_android_held',
      jsonb_build_object('want', v, 'play', pv, 'at', now())) where id = 1;   -- mức không đổi → trigger để nguyên
  end if;
end $do$;

commit;

notify pgrst, 'reload schema';
