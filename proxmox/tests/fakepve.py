#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Proxmox GIẢ cho thử cbhost: đóng vai lệnh `qm` và `pvesh` (tên lệnh = argv[1]), trạng thái ở file JSON $FAKE_PVE_STATE.
   Chỉ làm đủ những gì cbhost gọi: /cluster/resources, /nodes/<node>/storage, agent/file-write, qm config|clone|set|resize|start|stop|
   shutdown|reset|destroy|guest cmd ping|fstrim, /storage (27/12a: ổ lvmthin giả cho đo cơ cấu ổ). Ghi lại mọi lệnh vào "log" (để thử kiểm tra cbhost gọi gì)."""
import fcntl, json, os, re, socket, sys

ST = os.environ["FAKE_PVE_STATE"]


def load():
    try: return json.load(open(ST))
    except Exception: return {"vms": {}, "log": [], "linked_ok": True, "guest_after": 1}


def save(d):
    tmp = "%s.%d.tmp" % (ST, os.getpid())
    json.dump(d, open(tmp, "w")); os.replace(tmp, ST)


def opt(a, k, dflt=None):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else dflt


def main():
    tool, a = sys.argv[1], sys.argv[2:]
    d = load(); d["log"].append([tool] + a); node = socket.gethostname().split(".")[0]
    vms = d["vms"]
    out, rc = "", 0
    if tool == "pvesm":                                                # 27/11a · pvesm set local --content …
        if a[:2] == ["set", "local"] and "--content" in a: d["local_content"] = opt(a, "--content")
        else: rc, out = 2, "pvesm giả: không hỗ trợ " + " ".join(a)
    elif tool == "pvesh":
        if a[:2] == ["get", "/cluster/resources"]:
            out = json.dumps([{"type": "qemu", "node": node, "vmid": int(k), "name": v["name"], "status": v["status"], "template": 1 if v.get("template") else 0}
                              for k, v in vms.items()] + [{"type": "qemu", "node": "khac", "vmid": 999, "name": "may-node-khac", "status": "running", "template": 0}])
        elif a[:2] == ["get", "/storage"]:                              # 27/12a · cấu hình các ổ (loại ổ, VG, thin pool)
            out = json.dumps(d.get("storage_defs", [{"storage": "local-lvm", "type": "lvmthin", "vgname": "pve", "thinpool": "data", "content": "images,rootdir"},
                                                    {"storage": "local", "type": "dir", "path": "/var/lib/vz", "content": "iso,vztmpl,backup"}]))
        elif a[:2] == ["get", "/storage/local"]:
            out = json.dumps({"storage": "local", "content": d.get("local_content", "iso,vztmpl,backup")})
        elif a[:1] == ["get"] and re.fullmatch(r"/nodes/[^/]+/storage", a[1]):
            sts = [{"storage": "local-lvm", "active": 1, "content": "images,rootdir", "total": 1000 * 1073741824, "used": 120 * 1073741824},
                   {"storage": "local", "active": 1, "content": "iso,vztmpl,backup", "total": 100 * 1073741824, "avail": 60 * 1073741824}]
            if opt(a, "--content"): sts = [x for x in sts if opt(a, "--content") in x["content"]]
            out = json.dumps(sts)
        elif a[:1] == ["get"] and re.fullmatch(r"/nodes/[^/]+/storage/[^/]+/content", a[1]):
            st = a[1].split("/")[4]
            out = json.dumps([{"volid": v, "size": 4500000000, "content": "iso"} for v in d.get("isos", []) if v.startswith(st + ":")]
                             + ([{"volid": st + ":iso/../../etc/passwd.iso", "size": 1}] if st == "local" else []))
        elif a[:1] == ["get"] and re.fullmatch(r"/nodes/[^/]+/qemu/\d+/agent/file-read", a[1]):
            vid = a[1].split("/")[4]; v = vms.get(vid); f = (v or {}).get("files") or {}
            if not v or v["status"] != "running": rc, out = 500, "VM not running"
            elif opt(a, "--file") not in f: rc, out = 500, "can't open file"
            else: out = json.dumps({"content": f[opt(a, "--file")], "truncated": False})
        elif a[:1] == ["create"] and re.fullmatch(r"/nodes/[^/]+/qemu/\d+/agent/file-write", a[1]):
            vid = a[1].split("/")[4]; v = vms.get(vid)
            if not v or v["status"] != "running" or v.get("ga", 0) < d.get("guest_after", 1): rc, out = 500, "QEMU guest agent is not running"
            else: v.setdefault("files", {})[opt(a, "--file")] = opt(a, "--content")
        else:
            rc, out = 2, "pvesh giả: không hỗ trợ " + " ".join(a)
    else:
        cmd = a[0] if a else ""
        vid = a[1] if len(a) > 1 else ""
        v = vms.get(vid)
        if cmd == "guest" and len(a) >= 3 and a[1] == "exec":       # qm guest exec <vmid> --timeout N -- lệnh…
            vv = vms.get(a[2])
            ex = a[a.index("--") + 1:] if "--" in a else []
            if not vv or vv["status"] != "running": rc, out = 2, "VM not running"
            elif "-EncodedCommand" in ex:                           # lệnh PowerShell cố định của cbhost (nới ổ C): cần Windows đã lên (guest agent trả lời)
                import base64
                ps = base64.b64decode(ex[ex.index("-EncodedCommand") + 1]).decode("utf-16-le")
                vv.setdefault("execs", []).append(["powershell", ps])
                if vv.get("ga", 0) < d.get("guest_after", 1): rc, out = 2, "QEMU guest agent is not running"
                elif "Resize-Partition -DriveLetter C" in ps:
                    boot = sorted(vv["disks"])[0]
                    if d.get("grow_ok", True): vv["part_gb"] = vv["disks"][boot] - 1
                    out = json.dumps({"exitcode": 0, "exited": 1, "out-data": "%d\r\n" % vv.get("part_gb", 19)})
                else: out = json.dumps({"exitcode": 1, "exited": 1, "err-data": "lenh la"})
            else: vv.setdefault("execs", []).append(ex)
        elif cmd == "guest" and len(a) >= 4 and a[1] == "cmd" and a[3] == "fstrim":     # 27/12a · qm guest cmd <vmid> fstrim
            vv = vms.get(a[2])
            if not vv or vv["status"] != "running": rc, out = 2, "VM not running"
            elif d.get("fstrim_fail") or vv.get("ga", 0) < d.get("guest_after", 1): rc, out = 2, "QEMU guest agent is not running"
            else: vv["trims"] = vv.get("trims", 0) + 1; out = json.dumps({"paths": [{"path": "C:\\", "trimmed": 1073741824}]})
        elif cmd == "guest":                                        # qm guest cmd <vmid> ping
            vv = vms.get(a[2]) if len(a) >= 4 and a[1] == "cmd" and a[3] == "ping" else None
            if not vv or vv["status"] != "running": rc, out = 2, "VM not running"
            else:
                vv["ga"] = vv.get("ga", 0) + 1
                if vv["ga"] < d.get("guest_after", 1): rc, out = 2, "QEMU guest agent is not running"
        elif cmd == "config":
            if not v: rc, out = 2, "VM %s không có" % vid
            else:
                hw = dict(v.get("cfg") or {})
                if not ("--current" in a and opt(a, "--current") == "1"): hw.update(v.get("pending") or {})      # mặc định qm config hiện cả phần đổi còn chờ
                out = "\n".join(["name: " + v["name"]] + ["%s: %s" % (k, hw[k]) for k in ("cores", "memory") if hw.get(k) is not None]
                                  + ["%s: local-lvm:%svm-%s-disk-%d,size=%dG" % (k, ("base-%s-disk-%d/" % (v["from"], i)) if v.get("full") == "0" else "", vid, i, g)
                                     for i, (k, g) in enumerate(sorted(v["disks"].items()))]
                                  + ["%s: %s,media=cdrom" % (k, x) for k, x in sorted((v.get("cdrom") or {}).items())]
                                  + ["boot: order=" + ";".join(sorted(v["disks"]))] + (["template: 1"] if v.get("template") else []))
        elif cmd == "create":
            if vid in vms: rc, out = 2, "VM %s already exists" % vid
            else:
                m = re.match(r"^([^:]+):(\d+)", opt(a, "--scsi0", "") or "")
                iso = (opt(a, "--ide2", "") or "").split(",")[0]
                if not m and "--scsi0" in a: rc, out = 2, "thiếu ổ scsi0"
                elif "--ide2" in a and iso not in d.get("isos", []): rc, out = 2, "volume '%s' does not exist" % iso
                else: vms[vid] = {"name": opt(a, "--name", "vm"), "status": "stopped", "disks": {"scsi0": int(m.group(2))} if m else {}, "cdrom": {"ide2": iso} if iso else {},
                                  "cfg": {k[2:]: opt(a, k) for k in a if k.startswith("--")}, "files": {}}
        elif cmd == "clone":
            src, dst = a[1], a[2]
            if dst in vms: rc, out = 2, "VM %s đã có" % dst
            elif src not in vms or not vms[src].get("template"): rc, out = 2, "không có máy mẫu %s" % src
            elif opt(a, "--full") == "0" and not d.get("linked_ok", True): rc, out = 2, "linked clone feature is not available"
            else: vms[dst] = {"name": opt(a, "--name", "vm"), "status": "stopped", "disks": dict(vms[src]["disks"]), "cfg": {}, "from": src,
                              "full": opt(a, "--full"), "storage": opt(a, "--storage"), "files": dict(vms[src].get("files") or {})}
        elif not v:
            rc, out = 2, "VM %s không có" % vid
        elif cmd == "set":
            if d.get("set_fail") and "--cores" in a: rc, out = 2, "can't lock file"
            for k in ("--cores", "--memory", "--balloon", "--onboot", "--agent", "--tags", "--smbios1", "--sockets"):
                if k in a and rc == 0:
                    if k in ("--cores", "--memory") and v["status"] == "running": v.setdefault("pending", {})[k[2:]] = opt(a, k)   # máy đang chạy: chờ lần bật nguội kế
                    else: v.setdefault("cfg", {})[k[2:]] = opt(a, k)
            if "--name" in a: v["name"] = opt(a, "--name")
            if "import-from=" in (opt(a, "--scsi0") or ""): v["disks"]["scsi0"] = 3            # 27/11a · ổ nhập từ ảnh cloud (~3 GB)
            for k in [x for x in a if re.fullmatch(r"--(ide|sata)\d+", x)]:
                if (opt(a, k) or "").startswith("none"): v.setdefault("cdrom", {})[k[2:]] = "none"
        elif cmd == "template":
            if v["status"] != "stopped": rc, out = 2, "VM is running"
            else: v["template"] = True
        elif cmd == "resize":
            v["disks"][a[2]] = int(a[3].rstrip("G"))
        elif cmd == "start":
            if v["status"] == "running": rc, out = 2, "already running"
            else: v["status"], v["ga"] = "running", 0; v.setdefault("cfg", {}).update(v.pop("pending", None) or {}); v["boots"] = v.get("boots", 0) + 1
        elif cmd in ("stop", "shutdown"):
            v["status"] = "stopped"
        elif cmd == "reset":
            v["resets"] = v.get("resets", 0) + 1; v["ga"] = 0
        elif cmd == "destroy":
            kids = [k for k, x in vms.items() if x.get("full") == "0" and x.get("from") == vid] if v.get("template") else []
            if v["status"] == "running": rc, out = 2, "VM %s is running - destroy failed" % vid      # như Proxmox thật (27/11c)
            elif kids: rc, out = 2, "base volume 'base-%s-disk-0' is still in use by linked cloned" % vid   # 27/12a · như Proxmox thật
            else: vms.pop(vid)
        else:
            rc, out = 2, "qm giả: không hỗ trợ " + " ".join(a)
    save(d)
    if out: print(out)
    sys.exit(rc)


with open(ST + ".lock", "a") as _lk:                                # nhiều lệnh qm giả chạy song song (luồng nền cbhost) → lần lượt
    fcntl.flock(_lk, fcntl.LOCK_EX)
    main()
