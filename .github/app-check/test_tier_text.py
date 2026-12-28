# -*- coding: utf-8 -*-
"""Kiểm tra hiển thị chữ trên thẻ gói thuê máy (#112):
   Giữ nguyên chữ admin gõ (kể cả "Roblox" / "no roblox"); chỉ đổi tên cũ "Blue Roblox" → "Blue Plus".
   Chạy: python .github/app-check/test_tier_text.py [thư mục gốc repo]"""
import ast
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(".")

PASSED = 0
FAILED = 0


def check(name, cond, detail=""):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"OK {name}")
    else:
        FAILED += 1
        msg = f" ({detail})" if detail else ""
        print(f"LỖI {name}{msg}")


def read_text(rel_path):
    full = os.path.join(ROOT, rel_path)
    if not os.path.isfile(full):
        return None
    with open(full, "r", encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def extract_cpt_clean(src):
    """Cắt khối từ `const cptClean = t => {` tới dòng `};` đầu tiên sau nó."""
    m = re.search(r"^const cptClean = t => \{[\s\S]*?^\};", src, re.M)
    return m.group(0) if m else None


def test_html_file(rel_path, node_bin):
    src = read_text(rel_path)
    check(f"{rel_path}: tồn tại file", src is not None)
    if src is None:
        return

    check(
        f'{rel_path}: không còn replace(/roblox/gi, "game")',
        'replace(/roblox/gi, "game")' not in src,
    )
    check(
        f"{rel_path}: có câu gợi ý 'hiện y nguyên cho khách'",
        "hiện y nguyên cho khách" in src,
    )
    check(
        f"{rel_path}: không còn câu cũ 'tự đổi thành “game”'",
        "tự đổi thành “game”" not in src,
    )

    block = extract_cpt_clean(src)
    check(f"{rel_path}: tách được khối const cptClean", block is not None)
    if block is None:
        return

    if not node_bin:
        print(f"BỎ QUA {rel_path}: không có node để chạy thử cptClean")
        return

    js_harness = (
        block
        + "\n"
        + r"""
const assert = require("assert");
const inp = {
  name: "Blue Roblox",
  vi: "Treo Roblox 1 tab",
  en: "Roblox 1 tab",
  badge: "🔥 Bán chạy",
  fvi: ["Zalo, Facebook, TikTok, Telegram , no roblox", "Game 2D, nhàn rỗi, cờ, bài , không roblox"],
  fen: ["no roblox"]
};
const out = cptClean(inp);
assert.strictEqual(out.name, "Blue Plus", "name mismatch: " + JSON.stringify(out.name));
assert.strictEqual(out.vi, "Treo Roblox 1 tab", "vi mismatch: " + JSON.stringify(out.vi));
assert.strictEqual(out.en, "Roblox 1 tab", "en mismatch: " + JSON.stringify(out.en));
assert.strictEqual(out.badge, "🔥 Bán chạy", "badge mismatch: " + JSON.stringify(out.badge));
assert.deepStrictEqual(
  out.fvi,
  ["Zalo, Facebook, TikTok, Telegram , no roblox", "Game 2D, nhàn rỗi, cờ, bài , không roblox"],
  "fvi mismatch: " + JSON.stringify(out.fvi)
);
assert.deepStrictEqual(out.fen, ["no roblox"], "fen mismatch: " + JSON.stringify(out.fen));

const out2 = cptClean({ name: "blue  roblox vip", vi: "blue  roblox vip" });
assert.strictEqual(out2.name, "Blue Plus vip", "multi-space blue roblox mismatch: " + JSON.stringify(out2.name));
assert.strictEqual(out2.vi, "Blue Plus vip", "multi-space vi mismatch: " + JSON.stringify(out2.vi));

assert.strictEqual(cptClean(null), null, "null should pass through");
assert.strictEqual(cptClean(undefined), undefined, "undefined should pass through");
assert.strictEqual(cptClean(123), 123, "number should pass through");
assert.strictEqual(cptClean("Blue Roblox"), "Blue Roblox", "string non-object should pass through");
assert.strictEqual(cptClean(false), false, "boolean non-object should pass through");
console.log("NODE_OK");
"""
    )

    try:
        proc = subprocess.run(
            [node_bin, "-e", js_harness],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
        ok = proc.returncode == 0 and "NODE_OK" in proc.stdout
        detail = (proc.stderr or proc.stdout).strip()[:300]
        check(f"{rel_path}: chạy thử cptClean bằng node", ok, detail if not ok else "")
    except Exception as exc:
        check(f"{rel_path}: chạy thử cptClean bằng node", False, str(exc))


def test_bluepc_file(rel_path):
    src = read_text(rel_path)
    check(f"{rel_path}: tồn tại file", src is not None)
    if src is None:
        return

    try:
        tree = ast.parse(src, filename=rel_path)
    except SyntaxError as exc:
        check(f"{rel_path}: phân tích AST hợp lệ", False, str(exc))
        return

    fn_node = None
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "tier_clean":
            fn_node = node
            break

    check(f"{rel_path}: tìm thấy hàm tier_clean qua ast", fn_node is not None)
    if fn_node is None:
        return

    mod = ast.Module(body=[fn_node], type_ignores=[])
    ast.fix_missing_locations(mod)
    ns = {}
    try:
        exec("import re\n", ns)
        exec(compile(mod, rel_path, "exec"), ns)
        tier_clean = ns["tier_clean"]
    except Exception as exc:
        check(f"{rel_path}: nạp hàm tier_clean", False, str(exc))
        return

    cases = [
        ("Zalo, Facebook, TikTok, Telegram , no roblox", "Zalo, Facebook, TikTok, Telegram , no roblox"),
        ("Game 2D, nhàn rỗi, cờ, bài , không roblox", "Game 2D, nhàn rỗi, cờ, bài , không roblox"),
        ("Blue Roblox", "Blue Plus"),
        ("blue  roblox vip", "Blue Plus vip"),
        (None, ""),
        ("Treo Roblox 1 tab", "Treo Roblox 1 tab"),
    ]
    for inp, expected in cases:
        try:
            got = tier_clean(inp)
            check(
                f"{rel_path}: tier_clean({inp!r}) == {expected!r}",
                got == expected,
                f"nhận được {got!r}",
            )
        except Exception as exc:
            check(f"{rel_path}: tier_clean({inp!r})", False, str(exc))


def extract_java_clean(src):
    """Lấy thân hàm `static String clean(String s) { ... }` tới dấu `}` đóng hàm."""
    m = re.search(r"static\s+String\s+clean\s*\(\s*String\s+s\s*\)\s*\{", src)
    if not m:
        return None
    i = m.end() - 1
    depth = 0
    in_str = False
    esc = False
    n = len(src)
    while i < n:
        ch = src[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "/" and i + 1 < n and src[i + 1] == "/":
                nl = src.find("\n", i)
                i = n if nl == -1 else nl
                continue
            elif ch == "/" and i + 1 < n and src[i + 1] == "*":
                end = src.find("*/", i + 2)
                i = n if end == -1 else end + 2
                continue
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return src[m.start() : i + 1]
        i += 1
    return None


def test_tiers_java():
    rel_path = os.path.join("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "Tiers.java")
    src = read_text(rel_path)
    check(f"{rel_path}: tồn tại file", src is not None)
    if src is None:
        return

    body = extract_java_clean(src)
    check(f"{rel_path}: tách được hàm static String clean(String s)", body is not None)
    if body is None:
        return

    check(f"{rel_path}: clean() có pattern blue\\\\s*roblox", r"blue\\s*roblox" in body)
    check(
        f'{rel_path}: clean() không còn "(?i)roblox", "game"',
        '"(?i)roblox", "game"' not in body,
    )

    javac_bin = shutil.which("javac")
    java_bin = shutil.which("java")
    if not javac_bin or not java_bin:
        print("BỎ QUA (không có javac)")
        return

    java_cases = [
        ("Zalo, Facebook, TikTok, Telegram , no roblox", "Zalo, Facebook, TikTok, Telegram , no roblox"),
        ("Game 2D, nhàn rỗi, cờ, bài , không roblox", "Game 2D, nhàn rỗi, cờ, bài , không roblox"),
        ("Blue Roblox", "Blue Plus"),
        ("blue  roblox vip", "Blue Plus vip"),
        (None, None),
        ("Treo Roblox 1 tab", "Treo Roblox 1 tab"),
    ]

    def java_lit(val):
        if val is None:
            return "null"
        return json.dumps(val, ensure_ascii=False)

    checks_java = []
    for idx, (inp, exp) in enumerate(java_cases):
        checks_java.append(
            f'        check({idx}, {java_lit(inp)}, {java_lit(exp)});'
        )

    java_src = (
        "import java.util.Objects;\n"
        "public class T {\n"
        "    " + body + "\n"
        "    static void check(int idx, String inp, String exp) {\n"
        "        String got = clean(inp);\n"
        "        if (!Objects.equals(got, exp)) {\n"
        '            System.err.println("Case " + idx + " failed: expected=" + exp + " got=" + got);\n'
        "            System.exit(2);\n"
        "        }\n"
        "    }\n"
        "    public static void main(String[] args) {\n"
        + "\n".join(checks_java)
        + "\n"
        '        System.out.println("JAVA_OK");\n'
        "    }\n"
        "}\n"
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        java_file = os.path.join(tmpdir, "T.java")
        with open(java_file, "w", encoding="utf-8") as f:
            f.write(java_src)
        try:
            cproc = subprocess.run(
                [javac_bin, "-encoding", "UTF-8", java_file],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if cproc.returncode != 0:
                check(
                    f"{rel_path}: biên dịch và chạy thử clean() bằng javac/java",
                    False,
                    (cproc.stderr or cproc.stdout).strip()[:300],
                )
                return
            rproc = subprocess.run(
                [java_bin, "-Dfile.encoding=UTF-8", "-cp", tmpdir, "T"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            ok = rproc.returncode == 0 and "JAVA_OK" in rproc.stdout
            detail = (rproc.stderr or rproc.stdout).strip()[:300]
            check(
                f"{rel_path}: biên dịch và chạy thử clean() bằng javac/java",
                ok,
                detail if not ok else "",
            )
        except Exception as exc:
            check(f"{rel_path}: biên dịch và chạy thử clean() bằng javac/java", False, str(exc))


def main():
    node_bin = shutil.which("node")
    test_html_file(os.path.join("blueroblox-site", "index.html"), node_bin)
    test_html_file(os.path.join("windows", "index.html"), node_bin)
    test_bluepc_file(os.path.join("pc-client", "bluepc.py"))
    test_bluepc_file(os.path.join("pc-client", "pc-client", "bluepc.py"))
    test_tiers_java()

    total = PASSED + FAILED
    print(f"{PASSED}/{total} đạt")
    sys.exit(1 if FAILED > 0 else 0)


if __name__ == "__main__":
    main()
