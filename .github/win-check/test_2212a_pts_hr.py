# -*- coding: utf-8 -*-
"""22/12a · #1/#3 — 4G/Wi-Fi « vẫn hơi lag » dù mạng sạch: GIỜ KHUNG (pts) lấy bằng time.monotonic() — trên Windows chỉ nhích mỗi 15,6 ms
   → nhãn RTP của khung 30 FPS ra 31 / 47 ms xen kẽ (đo thật 22/12 trên web PC: 622 khung 31 ms · 110 khung 47 ms · 10 khung 16 ms)
   → app / web phát theo nhãn = giật (S25U 4G: chỉ 55 % khung lên màn đúng nhịp 33,3 ms).
   1. hr_mono() (perf_counter, cùng gốc time.monotonic) + PtsMap: pts theo NHỊP NGUỒN (pts máy Android / nhãn RTP ffmpeg) → đều 33,3 ms,
      không vượt giờ thật, tự đặt lại gốc khi trễ tăng > 150 ms / pts lùi / nhảy > 2 giây, luôn tăng.
   2. Mọi phép trừ với pts dùng hr_mono (lag_ms · chờ lát · hàng chờ gửi) — không trộn 2 đồng hồ.
   3. playout-delay: 4G/5G 10..100 ms · Wi-Fi 10..80 ms; rtc_pd ép min ≥ 5 (min 0 = libwebrtc vẽ khung ngay khi tới, bỏ nhịp).
   Chạy: python .github/win-check/test_2212a_pts_hr.py"""
import importlib.util, io, os, random, re, statistics, sys, time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


def run_map(m, frames):
    """frames = [(src_us, now_us)] → danh sách pts PtsMap trả ra (giả giờ máy chủ bằng now_us)."""
    pm = m.PtsMap(); out = []; real = m.hr_us
    try:
        for src, now in frames:
            m.hr_us = lambda n=now: n
            out.append((pm.map(src), now))
    finally:
        m.hr_us = real
    return out


sua = load_mod("sua_2212a", "windows", "sua-tat-ca.py")
MUST_BS = sua.MUST.get("bluestream.py", ())
for nhan, rel in (("bluestream (cloud phone)", ("windows", "bluestream.py")), ("real_stream (máy thật)", ("realphone", "real_stream.py"))):
    print("==", nhan, "==")
    m = load_mod("m2212a_" + rel[-1].split(".")[0], *rel)
    S = rd(*rel)

    print(" 1. đồng hồ độ phân giải cao")
    xs = []; t0 = m.hr_mono()
    for _ in range(4000):
        a = m.hr_mono(); b = m.hr_mono()
        while b == a: b = m.hr_mono()
        xs.append(b - a)
    ck("hr_mono nhích < 1 ms (time.monotonic trên Windows: 15,6 ms)", min(xs) < 0.001, min(xs))
    ck("hr_mono cùng gốc time.monotonic (lệch < 50 ms)", abs(m.hr_mono() - time.monotonic()) < 0.05, m.hr_mono() - time.monotonic())

    print(" 2. PtsMap — nhịp nguồn đều dù giờ nhận rung")
    rnd = random.Random(2212)
    T0 = 5_000_000_000; fr = []
    for k in range(300):
        lat = 20_000 + rnd.randint(0, 15_000)                          # trễ adb / bộ nén / mạng 20–35 ms
        q = 15_625 * ((T0 + k * 33_333 + lat) // 15_625)                # giờ nhận còn bị lượng tử 15,6 ms như time.monotonic cũ
        fr.append((k * 33_333 + 1, max(q, T0 + k * 33_333 + lat)))
    out = run_map(m, fr)
    ds = [out[i][0] - out[i - 1][0] for i in range(20, len(out))]
    ck("300 khung 30 FPS: khoảng cách nhãn lệch chuẩn < 2 ms (sau 20 khung bám gốc)", statistics.pstdev(ds) < 2000, statistics.pstdev(ds))
    ck("≥ 95 % khoảng cách đúng 33,3 ms ± 0,5 ms (hết cụm 31 / 47 ms)", sum(1 for d in ds if abs(d - 33_333) <= 500) >= 0.95 * len(ds),
       sorted(set(ds))[:12])
    ck("nhãn luôn tăng và không vượt giờ nhận", all(out[i][0] > out[i - 1][0] for i in range(1, len(out))) and all(p <= n for p, n in out))
    # trễ vọt 300 ms trong 10 khung (máy ảo khựng) rồi trở lại bình thường
    fr2 = []; prev = 0
    for k in range(120):                                               # khung tới ĐÚNG THỨ TỰ (luồng TCP / adb): khựng xong thì dồn cục 1 ms / khung
        lat = 25_000 + (300_000 if 50 <= k < 60 else 0)
        now = max(prev + 1_000, T0 + k * 33_333 + lat); prev = now
        fr2.append((k * 33_333 + 1, now))
    out2 = run_map(m, fr2)
    ck("trễ vọt 300 ms rồi dồn cục: nhãn vẫn tăng + không vượt giờ nhận", all(out2[i][0] > out2[i - 1][0] for i in range(1, len(out2)))
       and all(p <= n for p, n in out2), [(p - n) for p, n in out2 if p > n][:5])
    ds2 = [out2[i][0] - out2[i - 1][0] for i in range(80, 120)]
    ck("hết khựng → nhịp lại đúng 33,3 ms", all(abs(d - 33_333) <= 1 for d in ds2), ds2[:6])
    # pts máy đứng yên (0) / lùi / nhảy 5 giây → dùng giờ nhận, vẫn tăng
    out3 = run_map(m, [(0, T0), (0, T0 + 33_000), (500_000, T0 + 66_000), (400_000, T0 + 99_000), (5_600_000, T0 + 132_000), (5_633_333, T0 + 165_500)])
    p3 = [p for p, _ in out3]
    ck("pts máy = 0 / lùi / nhảy 5 giây → theo giờ nhận, nhãn vẫn tăng", p3[:5] == [T0, T0 + 33_000, T0 + 66_000, T0 + 99_000, T0 + 132_000]
       and all(p3[i] > p3[i - 1] for i in range(1, len(p3))), p3)
    ck("2 khung cùng giờ nhận vẫn khác nhãn (cbrtc không phải đoán 16 ms)", run_map(m, [(1, T0), (0, T0)])[1][0] == T0 + 1)

    print(" 3. mọi chỗ tạo / so pts dùng đồng hồ mới")
    ck("không còn int(time.monotonic() * 1e6) / monotonic − held[3] / lag theo monotonic",
       "int(time.monotonic() * 1e6)" not in S and "time.monotonic() - held[3]" not in S and "int(time.monotonic() * 1000 - ack" not in S
       and "time.monotonic() - items[0][5]" not in S)
    ck("bộ nén ffmpeg: pts theo nhãn RTP (n × 90000/fps) qua PtsMap, nối vòng 32 bit",
       "rts = (pkt[4] << 24) | (pkt[5] << 16) | (pkt[6] << 8) | pkt[7]" in S and "d = (rts - rprev) & 0xFFFFFFFF" in S
       and "if d < 0x80000000: racc += d" in S and "ptsm.map(racc * 100 // 9 + 1)" in S)
    ck("scrcpy / cbvideo: pts của máy (62 bit thấp của gói) qua PtsMap", "ts = ptsm.map(pf & ((1 << 62) - 1))" in S and "ptsm = PtsMap()" in S)
    ck("chờ lát theo giờ NHẬN lát đầu (held[5]), không theo pts", "SLICE_WAIT_MAX - (hr_mono() - held[5])" in S
       and "held = [bytearray(au), key, key and bool(cfg), ts, [0], hr_mono()]" in S)
    ck("lag_ms · hàng chờ gửi · lệnh bỏ khung dùng hr_mono / hr_us",
       "self.lag_ms = int(hr_mono() * 1000 - ack / 1000)" in S and "if hr_mono() - items[0][5] > (" in S
       and "        t = hr_mono()\n        try: self.loop.call_soon_threadsafe(self._enqueue" in S and "self.on_au(None, False, False, hr_us())" in S)
    racc = 0; rprev = 0xFFFFF000
    for rts in (0x00000BB8, 0x00001770):
        d = (rts - rprev) & 0xFFFFFFFF
        if d < 0x80000000: racc += d
        rprev = rts
    ck("nhãn RTP tràn 32 bit vẫn cộng đúng (0xFFFFF000 → 0xBB8 → 0x1770)", racc == 0x1000 + 0xBB8 + 0xBB8, racc)

    print(" 4. playout-delay")
    ck("mặc định 4G/5G [10,100] · Wi-Fi [10,80]", m.RTC_PD == [10, 100] and m.RTC_PD_WIFI == [10, 80], (m.RTC_PD, m.RTC_PD_WIFI))
    ck('rtc_pd ép min ≥ 5: "0,20" → [5,20] · "0,3" → [5,5] · "off" → None', m.rtc_pd("0,20") == [5, 20] and m.rtc_pd("0,3") == [5, 5]
       and m.rtc_pd("off") is None and m.rtc_pd("10,100") == [10, 100])

    print(" 5. lớp bảo vệ + số đời")
    ck("dấu #205 còn (sess.last_rx = time.time() + cửa sổ 15 giây)", "sess.last_rx = time.time()" in S and "if time.time() - self.last_rx <= 15:" in S)
    if rel[-1] == "bluestream.py":
        lack = [x for x in MUST_BS if x not in S]
        ck(f"đủ {len(MUST_BS)} chuỗi MUST của sua-tat-ca cho bluestream.py", MUST_BS and not lack, lack)
    ck("cb-gen ≥ 2026122201", int(re.search(r"cb-gen:\s*(\d+)", S).group(1)) >= 2026122201)

print(f"\nKẾT QUẢ: {OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)
