#!/usr/bin/env bash
# 02/01 · #166 — Sinh CA thử + chứng chỉ HTTPS cho localhost và 127.0.0.1 (hạn 30 ngày).
# Chứng chỉ tạo lúc chạy, KHÔNG đưa vào kho mã.
set -euo pipefail

OUT_DIR="${1:-.}"
mkdir -p "$OUT_DIR"

CA_KEY="$OUT_DIR/ca.key"
CA_PEM="$OUT_DIR/ca.pem"
SRV_KEY="$OUT_DIR/srv.key"
SRV_CSR="$OUT_DIR/srv.csr"
SRV_PEM="$OUT_DIR/srv.pem"
CA_CNF="$OUT_DIR/ca.cnf"
SRV_CNF="$OUT_DIR/srv.cnf"
SRV_EXT="$OUT_DIR/srv.ext"

cleanup() {
  rm -f "$SRV_CSR" "$CA_CNF" "$SRV_CNF" "$SRV_EXT" "$OUT_DIR/ca.srl"
}
trap cleanup EXIT

cat > "$CA_CNF" <<'EOF'
[req]
distinguished_name = dn
x509_extensions = v3_ca
prompt = no

[dn]
CN = CloudBlue Test Root CA

[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign
subjectKeyIdentifier = hash
EOF

cat > "$SRV_CNF" <<'EOF'
[req]
distinguished_name = dn
prompt = no

[dn]
CN = localhost
EOF

cat > "$SRV_EXT" <<'EOF'
[v3_req]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid,issuer
subjectAltName = DNS:localhost, IP:127.0.0.1
EOF

# 1) Tạo CA thử tự ký (30 ngày)
openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 30 \
  -keyout "$CA_KEY" -out "$CA_PEM" \
  -config "$CA_CNF"

# 2) Tạo khoá riêng + CSR cho localhost / 127.0.0.1
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout "$SRV_KEY" -out "$SRV_CSR" \
  -config "$SRV_CNF"

# 3) Ký chứng chỉ máy chủ bằng CA thử (hạn 30 ngày, đủ SAN cho iOS/WKWebView)
openssl x509 -req -in "$SRV_CSR" \
  -CA "$CA_PEM" -CAkey "$CA_KEY" -CAcreateserial \
  -out "$SRV_PEM" -days 30 -sha256 \
  -extfile "$SRV_EXT" -extensions v3_req

chmod 600 "$CA_KEY" "$SRV_KEY"
echo "Da tao chung chi tai $OUT_DIR: ca.pem, srv.pem, srv.key"
