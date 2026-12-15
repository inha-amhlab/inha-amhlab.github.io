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

// 사진 크게 보기
document.addEventListener("click", (ev) => {
  const img = ev.target.closest("img[data-zoom]");
  if (!img) return;
  const box = document.createElement("div");
  box.className = "lightbox";
  box.innerHTML = `<img src="${img.currentSrc || img.src}" alt="">`;
  box.addEventListener("click", () => box.remove());
  document.addEventListener("keydown", function esc(k) { if (k.key === "Escape") { box.remove(); document.removeEventListener("keydown", esc); } });
  document.body.appendChild(box);
});

// 상단 메뉴 하위 메뉴 (Members ▾) — 마우스 올리기(CSS) + 클릭/터치 토글
(() => {
  const groups = [...document.querySelectorAll(".nav-group")];
  groups.forEach((g) => {
    const b = g.querySelector(".nav-parent");
    b.addEventListener("click", (ev) => {
      ev.stopPropagation();
      const open = !g.classList.contains("open");
      groups.forEach((o) => { o.classList.remove("open"); o.querySelector(".nav-parent").setAttribute("aria-expanded", "false"); });
      g.classList.toggle("open", open);
      b.setAttribute("aria-expanded", open);
    });
  });
  document.addEventListener("click", () => groups.forEach((g) => { g.classList.remove("open"); g.querySelector(".nav-parent").setAttribute("aria-expanded", "false"); }));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") groups.forEach((g) => g.classList.remove("open")); });
})();

// 페이지가 열릴 때 마우스가 이미 메뉴 위에 있으면 하위 메뉴가 저절로 열리지 않게:
// 마우스가 메뉴 밖에서 한 번 움직인 뒤부터 '마우스 올리기'로 열린다.
(() => {
  const root = document.documentElement;
  const onMove = (e) => {
    if (e.target.closest && e.target.closest(".nav-group")) return;
    root.classList.add("nav-ready");
    document.removeEventListener("mousemove", onMove);
  };
  document.addEventListener("mousemove", onMove);
})();
