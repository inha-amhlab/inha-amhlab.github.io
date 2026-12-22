// 모바일 메뉴
(() => {
  const btn = document.querySelector(".nav-toggle");
  const nav = document.querySelector(".site-nav");
  if (btn && nav) btn.addEventListener("click", () => {
    const open = nav.classList.toggle("open");
    btn.setAttribute("aria-expanded", open);
  });
})();

// 논문 필터 (publications.html)
(() => {
  const groups = document.querySelector(".pub-groups");
  if (!groups) return;
  const state = { kind: "", index: "", topic: "", q: "" };
  const items = [...groups.querySelectorAll(".pub")];
  const countEl = document.querySelector(".result-count");

  const params = new URLSearchParams(location.search);
  if (params.get("topic")) state.topic = params.get("topic");

  function apply() {
    let n = 0;
    for (const li of items) {
      const ok =
        (!state.kind || li.dataset.kind === state.kind) &&
        (!state.index || li.dataset.index.startsWith(state.index.slice(0, 3))) &&
        (!state.topic || li.dataset.topics.split(" ").includes(state.topic)) &&
        (!state.q || li.dataset.search.includes(state.q));
      li.hidden = !ok;
      if (ok) n++;
    }
    for (const g of groups.querySelectorAll(".year-group")) {
      const visible = g.querySelectorAll(".pub:not([hidden])").length;
      g.hidden = visible === 0;
      g.querySelector(".count").textContent = visible;
    }
    countEl.textContent = n === items.length ? "" : `${n}편 표시 중`;
  }

  function bind(attr, key) {
    const btns = document.querySelectorAll(`[data-filter-${attr}]`);
    btns.forEach((b) => {
      if (b.dataset[`filter${attr[0].toUpperCase()}${attr.slice(1)}`] === state[key]) {
        btns.forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
      }
      b.addEventListener("click", () => {
        btns.forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        state[key] = b.dataset[`filter${attr[0].toUpperCase()}${attr.slice(1)}`];
        apply();
      });
    });
  }
  bind("kind", "kind");
  bind("index", "index");
  bind("topic", "topic");

  const search = document.querySelector(".search");
  search.addEventListener("input", () => { state.q = search.value.trim().toLowerCase(); apply(); });
  apply();
})();

// 사진 크게 보기 (data-gallery 가 있으면 ‹ › 로 여러 장 넘겨 보기)
document.addEventListener("click", (ev) => {
  const img = ev.target.closest("img[data-zoom]");
  if (!img) return;
  let list = [];
  try { list = JSON.parse(img.dataset.gallery || "[]"); } catch (_) { list = []; }
  if (!list.length) list = [img.currentSrc || img.src];
  let i = Math.max(0, list.indexOf(img.getAttribute("src")));
  const many = list.length > 1;
  const box = document.createElement("div");
  box.className = "lightbox";
  const en = document.documentElement.lang === "en";
  box.innerHTML = `<img src="" alt=""><button class="lb-close" aria-label="${en ? "Close" : "닫기"}">×</button>` + (many
    ? `<button class="lb-btn lb-prev" aria-label="${en ? "Previous photo" : "이전 사진"}">‹</button><button class="lb-btn lb-next" aria-label="${en ? "Next photo" : "다음 사진"}">›</button><div class="lb-count"></div>`
    : "");
  const big = box.querySelector("img"), cnt = box.querySelector(".lb-count");
  const show = (n) => { i = (n + list.length) % list.length; big.src = list[i]; if (cnt) cnt.textContent = `${i + 1} / ${list.length}`; };
  const close = () => { box.remove(); document.removeEventListener("keydown", onKey); };
  const onKey = (k) => {
    if (k.key === "Escape") close();
    else if (many && k.key === "ArrowLeft") show(i - 1);
    else if (many && k.key === "ArrowRight") show(i + 1);
  };
  box.addEventListener("click", (e) => {
    if (e.target.closest(".lb-prev")) show(i - 1);
    else if (e.target.closest(".lb-next")) show(i + 1);
    else if (e.target.closest(".lb-close")) close();
    // 모바일: 여러 장일 때 화면(사진 포함)을 눌러도 닫히지 않고 왼쪽 절반은 이전, 오른쪽 절반은 다음 (닫기는 ×)
    else if (many && (window.amhlWidth || window.innerWidth) <= 720) show(e.clientX < window.innerWidth / 2 ? i - 1 : i + 1);
    else if (many && e.target === big) show(i + 1);
    else close();
  });
  let x0 = null;
  box.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; }, { passive: true });
  box.addEventListener("touchend", (e) => {
    if (!many || x0 === null) return;
    const dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) show(dx < 0 ? i + 1 : i - 1);
  });
  document.addEventListener("keydown", onKey);
  show(i);
  document.body.appendChild(box);
});

// 상단 메뉴 하위 메뉴 (Members ▾) — 마우스 올리기(CSS) + 클릭/터치 토글
(() => {
  const groups = [...document.querySelectorAll(".nav-group")];
  groups.forEach((g) => {
    const b = g.querySelector(".nav-drop");
    // 하위 메뉴 항목을 누르면 (같은 페이지 안 이동이라도) 메뉴를 닫는다
    g.querySelectorAll(".nav-sub a").forEach((a) => a.addEventListener("click", () => {
      g.classList.remove("open");
      document.documentElement.classList.remove("nav-ready");
      const sn = document.querySelector(".site-nav"); if (sn) sn.classList.remove("open");
    }));
    b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const open = !g.classList.contains("open");
      groups.forEach((o) => { o.classList.remove("open"); o.querySelector(".nav-drop").setAttribute("aria-expanded", "false"); });
      g.classList.toggle("open", open);
      b.setAttribute("aria-expanded", open);
    });
  });
  document.addEventListener("click", () => groups.forEach((g) => { g.classList.remove("open"); g.querySelector(".nav-drop").setAttribute("aria-expanded", "false"); }));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") groups.forEach((g) => g.classList.remove("open")); });
})();

// 페이지가 열릴 때 마우스가 이미 메뉴 위에 있으면 하위 메뉴가 저절로 열리지 않게:
// 마우스가 메뉴 밖에서 한 번 움직인 뒤부터 '마우스 올리기'로 열린다.
(() => {
  const root = document.documentElement;
  const onMove = (e) => {
    if (e.target.closest && e.target.closest(".nav-group")) return;
    root.classList.add("nav-ready");
  };
  document.addEventListener("mousemove", onMove);
})();

// 첫 화면 인트로: 클릭·키를 누르면 바로 건너뛰고, 끝나면 정리 (시간 흐름은 CSS 에 있음)
(() => {
  const root = document.documentElement, ov = document.querySelector(".intro-overlay");
  if (!ov || !root.classList.contains("intro")) return;
  const done = () => { root.classList.remove("intro", "intro-skip-now"); ov.remove(); };
  const skip = () => root.classList.add("intro-skip-now");
  ov.addEventListener("click", skip);
  document.addEventListener("keydown", skip, { once: true });
  ov.addEventListener("animationend", (e) => { if (e.target === ov && e.animationName === "intro-out") done(); });
})();

// 메인 '함께 연구하는 사람들' 사진 슬라이드: 약 5초마다 다음 사진 (마우스를 올리면·화면에 안 보이면 멈춤, 동작 줄이기 설정이면 자동 넘김 없음)
(() => {
  const box = document.querySelector(".lab-rotator");
  if (!box) return;
  const slides = [...box.querySelectorAll(".lab-slide")], dots = [...box.querySelectorAll(".lab-dots button")];
  if (slides.length < 2) return;
  let i = 0, timer = null, hover = false, seen = false;
  const go = (n) => {
    slides[i].classList.remove("on"); dots[i].classList.remove("on");
    i = (n + slides.length) % slides.length;
    slides[i].classList.add("on"); dots[i].classList.add("on");
    const next = slides[(i + 1) % slides.length].querySelector("img");
    if (next.loading === "lazy") next.loading = "eager";
  };
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const stop = () => { clearInterval(timer); timer = null; };
  const start = () => { stop(); if (!reduce && seen && !hover && !document.hidden) timer = setInterval(() => go(i + 1), 5000); };
  dots.forEach((d, n) => d.addEventListener("click", () => { go(n); start(); }));
  box.querySelector(".lab-prev").addEventListener("click", () => { go(i - 1); start(); });
  box.querySelector(".lab-next").addEventListener("click", () => { go(i + 1); start(); });
  let x0 = null;
  box.addEventListener("touchstart", (e) => { x0 = e.touches[0].clientX; }, { passive: true });
  box.addEventListener("touchend", (e) => {
    if (x0 === null) return;
    const dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 40) { go(dx < 0 ? i + 1 : i - 1); start(); }
  });
  box.addEventListener("mouseenter", () => { hover = true; stop(); });
  box.addEventListener("mouseleave", () => { hover = false; start(); });
  document.addEventListener("visibilitychange", start);
  new IntersectionObserver((es) => { seen = es[0].isIntersecting; start(); }, { threshold: 0.3 }).observe(box);
})();

// 연구 페이지 영상: 화면에 보일 때만 재생하고 벗어나면 멈춤 (데이터·배터리 절약).
// '동작 줄이기'(prefers-reduced-motion) 설정이면 자동 재생하지 않고 재생 버튼(controls)을 보여 준다.
(() => {
  const vids = [...document.querySelectorAll("video[data-autoplay]")];
  if (!vids.length) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
    vids.forEach((v) => { v.controls = true; });
    return;
  }
  const io = new IntersectionObserver((es) => es.forEach((en) => {
    const v = en.target;
    if (en.isIntersecting) { const p = v.play(); if (p) p.catch(() => { v.controls = true; }); }
    else v.pause();
  }), { threshold: 0.25 });
  vids.forEach((v) => io.observe(v));
})();
