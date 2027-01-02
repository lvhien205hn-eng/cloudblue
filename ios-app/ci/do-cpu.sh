#!/usr/bin/env bash
# 02/01 · #166 — Đo mức dùng CPU mỗi giây của tiến trình com.apple.WebKit.* và CloudBlue trên máy ảo iOS.
set -euo pipefail

OUT_FILE="${1:-}"
INTERVAL="${2:-1}"

log_line() {
  if [ -n "$OUT_FILE" ]; then
    printf '%s\n' "$1" >> "$OUT_FILE"
  else
    printf '%s\n' "$1"
  fi
}

if [ -n "$OUT_FILE" ]; then
  mkdir -p "$(dirname "$OUT_FILE")"
  : > "$OUT_FILE"
fi

log_line "ts,pid,cpu_pct,rss_kb,comm"

running=1
trap 'running=0' INT TERM

while [ "$running" -eq 1 ]; do
  ts="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  # Lọc tiến trình WebKit của máy ảo và ứng dụng CloudBlue
  ps -axo pid=,pcpu=,rss=,comm= 2>/dev/null \
    | awk -v ts="$ts" '
        /com\.apple\.WebKit/ || /CloudBlue(\.app)?($|\/)/ {
          pid=$1; cpu=$2; rss=$3;
          $1=""; $2=""; $3="";
          sub(/^[[:space:]]+/, "");
          gsub(/,/, ";");
          printf "%s,%s,%s,%s,%s\n", ts, pid, cpu, rss, $0
        }
      ' \
    | while IFS= read -r line; do
        log_line "$line"
      done || true
  sleep "$INTERVAL"
done
