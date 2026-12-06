# -*- coding: utf-8 -*-
"""tests_rtc.py — 06/12a: Kiểm thử headless đường UDP (WebRTC) cho app PC CloudBlue (không mở cửa sổ pygame).

Chạy:
    python pc-client/tests_rtc.py
Tuỳ chọn biến môi trường:
    CB_TEST_WS    mặc định ws://127.0.0.1:18020/v2/stream
    CB_TEST_PHONE mặc định 22222222-3333-4444-8555-666666666666
"""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import brstream
import rtclink

WS_URL = os.environ.get("CB_TEST_WS") or "ws://127.0.0.1:18020/v2/stream"
PHONE_ID = os.environ.get("CB_TEST_PHONE") or "22222222-3333-4444-8555-666666666666"
TOKEN = os.environ.get("CB_TEST_TOKEN") or "test"


def run_unit_checks():
    """Kiểm tra nhanh logic định tuyến thao tác, cờ tắt UDP, chế độ PC / xem trước."""
    checks = []

    def add(name, ok, detail=""):
        checks.append((name, bool(ok), detail))

    add("Import rtclink & aiortc khả dụng", rtclink.available(), "" if rtclink.available() else rtclink.IMPORT_ERROR)

    old_env = os.environ.get("CB_RTC")
    try:
        os.environ["CB_RTC"] = "0"
        r_env = rtclink.disabled_reason({})
        add("Tắt UDP bằng CB_RTC=0", bool(r_env), r_env)
        os.environ.pop("CB_RTC", None)
        r_pref = rtclink.disabled_reason({"rtc": False})
        add("Tắt UDP bằng settings.json rtc=false", bool(r_pref), r_pref)
        add("Mặc định bật UDP", rtclink.enabled({}), "")
    finally:
        if old_env is None:
            os.environ.pop("CB_RTC", None)
        else:
            os.environ["CB_RTC"] = old_env

    # Máy PC và chế độ xem trước KHÔNG bao giờ bật rtc trong HELLO
    c_pc = brstream.StreamClient({}, lambda force=False: "", PHONE_ID, None, kind="pc", rtc=True)
    c_pv = brstream.StreamClient({}, lambda force=False: "", PHONE_ID, None, mode="preview", rtc=True)
    c_ph = brstream.StreamClient({}, lambda force=False: "", PHONE_ID, None, kind="phone", rtc=True)
    add("Chặn UDP cho máy PC và xem trước", (not c_pc.rtc) and (not c_pv.rtc) and c_ph.rtc,
        f"pc={c_pc.rtc} preview={c_pv.rtc} phone={c_ph.rtc}")

    # Kiểm tra định tuyến _send: 6 loại thao tác đi DataChannel (≤ 60000 B), loại khác và gói > 60000 B luôn đi TCP
    dc_log = []
    tcp_log = []

    class DummyConn:
        def send(self, t, p):
            tcp_log.append((t, len(p)))

    c_ph.conn = DummyConn()
    c_ph.rtc_on = True
    c_ph.rtc_sender = lambda t, p: (dc_log.append((t, len(p))), True)[1]

    c_ph.touch(0, 0, 0.5, 0.5)
    c_ph.key(0, 4, 0)
    c_ph.text("abc")
    c_ph.scroll(0.5, 0.5, 0, 120)
    c_ph.cmd("back")
    c_ph.clip_set("hi", True)
    # Quá 60000 byte → phải về TCP
    c_ph.clip_set("x" * 60001, False)
    # Loại không thuộc RTC_IN → luôn đi TCP
    c_ph.keyframe()
    c_ph.quality("bal")
    c_ph.audio_ctl(True)
    c_ph.mouse(0, 0, 0.5, 0.5)
    c_ph.rtc_send({"t": "st"})

    dc_types = [t for t, _ in dc_log]
    tcp_types = [t for t, _ in tcp_log]
    want_dc = [brstream.C_TOUCH, brstream.C_KEY, brstream.C_TEXT, brstream.C_SCROLL, brstream.C_CMD, brstream.C_CLIP]
    want_tcp = [brstream.C_CLIP, brstream.C_KEYFRAME, brstream.C_QUALITY, brstream.C_AUDIO_CTL, brstream.C_MOUSE, brstream.C_RTC]
    add("Định tuyến 6 thao tác qua DataChannel, còn lại & >60KB qua TCP",
        dc_types == want_dc and tcp_types == want_tcp,
        f"dc={[hex(x) for x in dc_types]} tcp={[hex(x) for x in tcp_types]}")
    return checks


def run_live_test(timeout_s=20.0):
    """Nối thật tới máy chủ bluestream --selftest qua WS + WebRTC UDP."""
    checks = []
    state = {
        "welcome": None,
        "rtc_rx": [],
        "rtc_tx": [],
        "udp_frames": 0,
        "first_wh": None,
        "rgb_ok": False,
        "tcp_vid_before_on": 0,
        "tcp_vid_after_on": 0,
        "err": "",
        "fallback": 0,
        "stats_seen": 0,
    }
    lock = threading.Lock()
    done_frames = threading.Event()
    got_on = threading.Event()
    got_st = threading.Event()
    got_err = threading.Event()

    def on_frame(fr):
        with lock:
            state["udp_frames"] += 1
            n = state["udp_frames"]
            if state["first_wh"] is None:
                state["first_wh"] = (fr.width, fr.height)
            if not state["rgb_ok"]:
                arr = fr.to_ndarray(format="rgb24")
                state["rgb_ok"] = (arr.shape[0] == fr.height and arr.shape[1] == fr.width and arr.shape[2] == 3)
        if n >= 30:
            done_frames.set()

    def on_fallback():
        with lock:
            state["fallback"] += 1

    rtc = rtclink.RtcLink(
        on_frame=on_frame,
        on_fallback=on_fallback,
        log_fn=lambda *a: print("  [rtc]", *a),
    )

    ep = {"stream": {"ws": WS_URL}}
    cli = None

    def on_event(k, d):
        if k == "welcome":
            with lock:
                state["welcome"] = d
            rtc.start(cli, want=bool(isinstance(d, dict) and d.get("rtc")))
        elif k == "rtc":
            with lock:
                state["rtc_rx"].append(d.get("t") if isinstance(d, dict) else "?")
            rtc.on_msg(d)
        elif k == "video":
            with lock:
                if rtc.is_on:
                    state["tcp_vid_after_on"] += 1
                else:
                    state["tcp_vid_before_on"] += 1
        elif k == "stats":
            with lock:
                state["stats_seen"] += 1
            rtc.note_server_stats(d)
        elif k == "state":
            if d and d[0] in ("error", "kicked"):
                with lock:
                    state["err"] = f"{d[0]}: {d[1]}"
                got_err.set()

    cli = brstream.StreamClient(ep, lambda force=False: TOKEN, PHONE_ID, on_event, q="bal", client="pc", rtc=True)

    # Bọc rtc_send để ghi nhận các loại tin C_RTC đã gửi (offer / on / st / off)
    orig_rtc_send = cli.rtc_send

    def spy_rtc_send(obj):
        t = obj.get("t") if isinstance(obj, dict) else "?"
        with lock:
            state["rtc_tx"].append((t, obj if t != "offer" else {"t": "offer", "sdp_len": len(obj.get("sdp") or "")}))
        if t == "on":
            got_on.set()
        elif t == "st":
            got_st.set()
        return orig_rtc_send(obj)

    cli.rtc_send = spy_rtc_send
    cli.start()

    # Chờ đủ 30 khung UDP giải mã được (tối đa timeout_s giây)
    t_end = time.monotonic() + timeout_s
    while time.monotonic() < t_end and not done_frames.is_set() and not got_err.is_set():
        time.sleep(0.1)

    # Nếu đã bật UDP, chờ tối đa 2,5 giây để kịp gửi ít nhất 1 báo cáo "st" và DataChannel "open"
    if got_on.is_set() and not got_err.is_set():
        t_dc = time.monotonic() + 3.0
        while time.monotonic() < t_dc:
            dc = rtc._dc
            if dc is not None and dc.readyState == "open" and got_st.is_set():
                break
            time.sleep(0.05)

        # Gửi 20 lần chạm (10 cặp nhấn/nhả — mỗi lần gọi touch(0/1) đi ngay, không gộp move)
        for i in range(20):
            act = 0 if (i % 2 == 0) else 1
            cli.touch(act, 0, 0.3 + 0.01 * i, 0.5)
            time.sleep(0.01)
        # Chờ vòng asyncio đẩy hết 20 gói vào DataChannel
        t_flush = time.monotonic() + 1.5
        while time.monotonic() < t_flush and rtc.dc_sent < 20:
            time.sleep(0.02)

    # Đọc thông số trước khi đóng sạch
    status_before_close = rtc.status_line()
    dc_sent_cnt = rtc.dc_sent
    on_ms = rtc.on_ms
    pair = rtc.pair
    rtt = rtc.rtt
    offer_ok = rtc.offer_sent
    answer_ok = rtc.answer_got

    # Đóng sạch
    clean_close_ok = True
    try:
        rtc.shutdown(send_off=True)
        cli.close()
        time.sleep(0.2)
    except Exception as e:
        clean_close_ok = False
        state["err"] = (state["err"] + f" | close: {e}").strip(" |")

    wel = state["welcome"]
    tx_types = [t for t, _ in state["rtc_tx"]]
    st_objs = [o for t, o in state["rtc_tx"] if t == "st"]

    checks.append(("Nhận WELCOME có rtc=1",
                   isinstance(wel, dict) and wel.get("rtc") == 1,
                   f"welcome={ {k: wel.get(k) for k in ('ok', 'w', 'h', 'fps', 'rtc')} if isinstance(wel, dict) else wel }"))
    checks.append(("Gửi offer & nhận answer",
                   offer_ok and answer_ok and ("offer" in tx_types) and ("answer" in state["rtc_rx"]),
                   f"tx={tx_types} rx={state['rtc_rx']}"))
    checks.append(("Đã gửi gói 'on' chuyển sang UDP",
                   "on" in tx_types,
                   f"on_ms={on_ms} ms"))
    checks.append(("Giải mã ≥ 30 khung UDP (RGB24 hợp lệ)",
                   state["udp_frames"] >= 30 and state["rgb_ok"],
                   f"frames={state['udp_frames']} size={state['first_wh']} rgb_ok={state['rgb_ok']}"))
    checks.append(("Bỏ khung TCP video sau khi UDP bật",
                   state["tcp_vid_after_on"] == 0,
                   f"tcp_before_on={state['tcp_vid_before_on']} tcp_after_on={state['tcp_vid_after_on']}"))
    checks.append(("Gửi 20 lần chạm qua DataChannel 'in'",
                   dc_sent_cnt >= 20,
                   f"dc_sent={dc_sent_cnt}"))
    checks.append(("Báo cáo thống kê 'st' & dòng Thông số",
                   len(st_objs) >= 1,
                   f"st={st_objs[-1] if st_objs else None} | info='{status_before_close}' | pair={pair} rtt={rtt}"))
    checks.append(("Đóng sạch không lỗi",
                   clean_close_ok and not state["err"] and not rtc.is_on,
                   state["err"] or "OK"))
    return checks


def main():
    print("=== 1. Kiểm thử logic nội bộ (không cần mạng) ===")
    all_checks = run_unit_checks()
    for name, ok, det in all_checks:
        print(f"  [{'ĐẠT' if ok else 'HỎNG'}] {name}" + (f" — {det}" if det else ""))

    print(f"\n=== 2. Kiểm thử nối thật tới {WS_URL} (máy {PHONE_ID}) ===")
    live_checks = run_live_test()
    for name, ok, det in live_checks:
        print(f"  [{'ĐẠT' if ok else 'HỎNG'}] {name}" + (f" — {det}" if det else ""))

    total = all_checks + live_checks
    passed = sum(1 for _, ok, _ in total if ok)
    print(f"\nTỔNG KẾT: {passed}/{len(total)} mục ĐẠT.")
    return 0 if passed == len(total) else 1


if __name__ == "__main__":
    sys.exit(main())
