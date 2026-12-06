// Full-screen viewer for paintings, the painting/size switch on a painting's page,
// the shop's sort menu, and the copy-email button.

(function () {
  const dialog = document.querySelector(".lightbox");
  const triggers = Array.from(document.querySelectorAll("[data-full]"));

  if (dialog && triggers.length) {
    const img = dialog.querySelector(".lightbox-stage img");
    const caption = dialog.querySelector(".lightbox-foot .caption");
    const count = dialog.querySelector(".lightbox-count");
    let current = 0;

    dialog.querySelector(".lightbox-steps").hidden = triggers.length < 2;

    function show(index) {
      current = (index + triggers.length) % triggers.length;
      const trigger = triggers[current];
      const thumb = trigger.querySelector("img");
      img.src = trigger.dataset.full;
      img.alt = thumb.alt;
      caption.innerHTML = trigger.closest("li").querySelector(".caption").innerHTML;
      count.textContent = `${current + 1} of ${triggers.length}`;
      // Warm up the neighbors so stepping through feels instant.
      [current - 1, current + 1].forEach((i) => {
        const next = triggers[(i + triggers.length) % triggers.length];
        new Image().src = next.dataset.full;
      });
    }

    triggers.forEach((trigger, index) => {
      trigger.addEventListener("click", () => {
        show(index);
        dialog.showModal();
      });
    });

    dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
    dialog.querySelector("[data-prev]").addEventListener("click", () => show(current - 1));
    dialog.querySelector("[data-next]").addEventListener("click", () => show(current + 1));

    dialog.addEventListener("keydown", (event) => {
      if (event.key === "ArrowLeft") show(current - 1);
      if (event.key === "ArrowRight") show(current + 1);
    });

    // Clicking the dark area around the painting closes the viewer.
    dialog.querySelector(".lightbox-stage").addEventListener("click", (event) => {
      if (event.target !== img) dialog.close();
    });

    let touchX = null;
    dialog.addEventListener("touchstart", (event) => {
      touchX = event.touches[0].clientX;
    }, { passive: true });
    dialog.addEventListener("touchend", (event) => {
      if (touchX === null) return;
      const dx = event.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 50) show(current + (dx < 0 ? 1 : -1));
      touchX = null;
    });
  }

  // A painting's page: switch between the painting and its size drawing.
  const media = document.querySelector(".product-media");
  const views = media && media.querySelector(".product-views");
  if (views) {
    const panes = {
      painting: media.querySelector(".product-wall:not(.size-wall)"),
      size: media.querySelector(".size-wall"),
    };
    const buttons = Array.from(views.querySelectorAll("[data-view]"));
    const select = (name) => {
      Object.entries(panes).forEach(([key, pane]) => {
        pane.hidden = key !== name;
      });
      buttons.forEach((button) => button.setAttribute("aria-pressed", String(button.dataset.view === name)));
    };
    buttons.forEach((button) => button.addEventListener("click", () => select(button.dataset.view)));
    views.hidden = false;
    select(location.hash === "#size" ? "size" : "painting");
  }

  // Shop: reorder the paintings from the "Sort by" menu.
  const sort = document.querySelector("#shop-sort");
  const list = document.querySelector("#shop-list");
  if (sort && list) {
    const items = Array.from(list.children);
    const num = (item, key) => Number(item.dataset[key]);
    const asListed = (a, b) => num(a, "index") - num(b, "index");
    const availableFirst = (a, b) => num(a, "rank") - num(b, "rank") || asListed(a, b);
    // Paintings that are not in a series go after the ones that are.
    const noSeries = (item) => Number(item.dataset.series === "");
    const orders = {
      availability: availableFirst,
      "price-asc": (a, b) => num(a, "price") - num(b, "price") || availableFirst(a, b),
      "price-desc": (a, b) => num(b, "price") - num(a, "price") || availableFirst(a, b),
      series: (a, b) =>
        noSeries(a) - noSeries(b) || a.dataset.series.localeCompare(b.dataset.series) || asListed(a, b),
    };
    const apply = (order) => items.slice().sort(orders[order]).forEach((item) => list.appendChild(item));

    sort.closest(".shop-sort").hidden = false;
    // Keep the chosen order when coming back from a painting's page.
    let saved = null;
    try {
      saved = sessionStorage.getItem("shop-sort");
    } catch {}
    if (saved && orders[saved]) {
      sort.value = saved;
      apply(saved);
    }
    sort.addEventListener("change", () => {
      apply(sort.value);
      try {
        sessionStorage.setItem("shop-sort", sort.value);
      } catch {}
    });
  }

  const copy = document.querySelector(".copy-email");
  if (copy && navigator.clipboard) {
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(copy.dataset.email);
        copy.textContent = "Email address copied";
      } catch {
        copy.textContent = "Couldn't copy. Select the address above instead.";
      }
    });
  }
})();
