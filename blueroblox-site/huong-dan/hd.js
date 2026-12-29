/* Trang hướng dẫn CloudBlue: bấm ảnh là phát video ngay trong trang; video hẹn giờ thì tới giờ mới mở. Viết kiểu ES5 cho máy cũ. */
(function () {
  "use strict";
  var ds = document.querySelectorAll(".vd[data-yt]"), i;
  function hen(d, en) {
    var o = { hour: "2-digit", minute: "2-digit", day: "numeric", month: en ? "short" : "numeric", timeZoneName: en ? "short" : undefined };
    try { return new Intl.DateTimeFormat(en ? "en-US" : "vi-VN", o).format(d); } catch (e) { return d.toLocaleString(); }
  }
  function gan(f) {
    var a = f.querySelector("a"), n = f.querySelector(".nhan"), ma = f.getAttribute("data-yt"), en = f.getAttribute("data-ng") === "en";
    var luc = f.getAttribute("data-luc"), t = luc ? new Date(luc) : null;
    if (!a || !/^[\w-]{11}$/.test(ma)) return;
    if (t && t.getTime() > Date.now()) {
      f.className += " cho"; a.href = "https://www.youtube.com/@cloudbluevn";
      if (n) n.textContent = (en ? "Video premieres " : "Video ra mắt lúc ") + hen(t, en);
      return;
    }
    var ld = document.getElementById("vd-ld");
    if (ld) { var s = document.createElement("script"); s.type = "application/ld+json"; s.text = ld.textContent; document.head.appendChild(s); }
    a.addEventListener("click", function (ev) {
      if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button) return;
      ev.preventDefault();
      var k = document.createElement("div"), v = document.createElement("iframe");
      k.className = "khungvd";
      v.src = "https://www.youtube-nocookie.com/embed/" + ma + "?autoplay=1&rel=0&playsinline=1&hl=" + (en ? "en" : "vi");
      v.title = a.getAttribute("aria-label") || "Video"; v.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen"; v.allowFullscreen = true;
      k.appendChild(v); a.parentNode.replaceChild(k, a);
    });
  }
  for (i = 0; i < ds.length; i++) gan(ds[i]);
})();
