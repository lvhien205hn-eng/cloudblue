package shop.blueroblox.app;

import org.json.JSONArray;
import org.json.JSONObject;

/** 11/12e · SQL v95: cloudphone_status trả thêm "rooms" = [[RAM trống, nhân trống], …] của TỪNG máy chủ (đã trừ ngưỡng tự ngừng
 *  + đơn đang chờ). Máy chủ chỉ nhận máy khi còn chỗ trên CHÍNH NÓ → đếm số máy xếp được ở từng máy chủ (trước so TỔNG chỗ trống
 *  → đơn 16GB qua được rồi treo 10 phút "chưa nhận đơn — đã hoàn tiền"). SQL cũ chưa có rooms → so tổng như trước. */
final class CpFit {
    private CpFit() { }

    /** Số máy (ram, cpu) xếp được · -1 = SQL chưa có rooms. */
    static int slots(JSONObject a, double ram, double cpu) {
        JSONArray rs = a == null ? null : a.optJSONArray("rooms");
        if (rs == null) return -1;
        double r0 = Math.max(ram, 0.01), c0 = Math.max(cpu, 0.01);
        int n = 0;
        for (int i = 0; i < rs.length(); i++) {
            JSONArray x = rs.optJSONArray(i);
            if (x == null || x.length() < 2) continue;
            double fr = x.optDouble(0, 0), fc = x.optDouble(1, 0);
            if (Double.isNaN(fr) || Double.isNaN(fc)) continue;
            n += (int) Math.max(0, Math.min(Math.floor((fr + 1e-6) / r0), Math.floor((fc + 1e-6) / c0)));
        }
        return n;
    }

    /** Xếp được q máy (ram, cpu)? Chưa có rooms → so tổng free_ram / free_cpu như cũ. */
    static boolean fits(JSONObject a, double ram, double cpu, int q) {
        if (a == null) return false;
        int k = Math.max(1, q), n = slots(a, ram, cpu);
        if (n >= 0) return n >= k;
        return !(a.optDouble("free_ram", 0) < ram * k || a.optDouble("free_cpu", 0) < cpu * k);
    }

    /** Câu báo khi không xếp đủ (bản Android v, q máy ram/cpu). */
    static String why(JSONObject a, String v, int ram, int cpu, int q) {
        int n = slots(a, ram, cpu);
        if (n > 0) return Ui.L("Máy chủ Android " + v + " chỉ còn chỗ cho " + n + " máy " + ram + "GB · " + cpu + " nhân — chọn ít máy hơn, cấu hình nhỏ hơn hoặc bản Android khác.",
                "Android " + v + " servers only have room for " + n + " phone(s) of " + ram + "GB · " + cpu + " cores — choose fewer phones, a smaller setup or another version.");
        if (n == 0) {
            JSONArray rs = a.optJSONArray("rooms");
            double br = 0, bc = 0, bk = -1;
            for (int i = 0; rs != null && i < rs.length(); i++) {
                JSONArray x = rs.optJSONArray(i);
                if (x == null || x.length() < 2) continue;
                double k = Math.min(x.optDouble(0, 0) / Math.max(ram, 0.01), x.optDouble(1, 0) / Math.max(cpu, 0.01));
                if (k > bk) { bk = k; br = x.optDouble(0, 0); bc = x.optDouble(1, 0); }
            }
            String tail = bk >= 0 ? Ui.L(" — máy chủ trống nhất còn " + (int) br + "GB RAM · " + (int) bc + " nhân", " — the emptiest server has " + (int) br + "GB RAM · " + (int) bc + " cores free") : "";
            return Ui.L("Chưa máy chủ Android " + v + " nào còn đủ chỗ cho máy " + ram + "GB · " + cpu + " nhân", "No Android " + v + " server has room for a " + ram + "GB · " + cpu + "-core phone")
                    + tail + Ui.L(" — chọn cấu hình nhỏ hơn hoặc bản Android khác.", " — choose a smaller setup or another version.");
        }
        return Ui.L("Máy chủ Android " + v + " chỉ còn trống " + (int) a.optDouble("free_ram", 0) + "GB RAM · " + (int) a.optDouble("free_cpu", 0) + " nhân — chọn cấu hình nhỏ hơn hoặc bản Android khác.",
                "The Android " + v + " server only has " + (int) a.optDouble("free_ram", 0) + "GB RAM · " + (int) a.optDouble("free_cpu", 0) + " cores free.");
    }
}
