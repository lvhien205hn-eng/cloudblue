// Khách đang ở TRONG hay NGOÀI Việt Nam (theo IP — nền tảng chạy web ghi sẵn mã nước vào yêu cầu). Trang điều khiển máy (play.html) dùng
// để chọn đường nối thử trước. Chỉ trả đúng 1 số: { "vn": 1 } trong nước · { "vn": 0 } nước ngoài · { "vn": -1 } không rõ.
// KHÔNG trả IP, không trả tên nước, không đọc / ghi gì khác, không cần đăng nhập.
module.exports = (req, res) => {
  res.setHeader("Cache-Control", "private, no-store");
  const c = String((req.headers && req.headers["x-vercel-ip-country"]) || "").trim().toUpperCase();
  res.status(200).json({ vn: !/^[A-Z]{2}$/.test(c) ? -1 : c === "VN" ? 1 : 0 });
};
