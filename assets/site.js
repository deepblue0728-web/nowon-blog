(function () {
  "use strict";

  // 머리 테두리: 스크롤이 내려가면 살짝 진하게
  var head = document.querySelector(".site-head");
  if (head) {
    var onScroll = function () {
      head.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // 카테고리 필터
  var chips = Array.prototype.slice.call(document.querySelectorAll(".chip"));
  var cards = Array.prototype.slice.call(document.querySelectorAll(".card"));
  var empty = document.querySelector(".empty");
  if (!chips.length || !cards.length) return;

  var apply = function (key, updateHash) {
    var shown = 0;
    chips.forEach(function (chip) {
      var on = chip.getAttribute("data-filter") === key;
      chip.classList.toggle("is-on", on);
      chip.setAttribute("aria-pressed", on ? "true" : "false");
    });
    cards.forEach(function (card) {
      var match = key === "all" || card.getAttribute("data-cat") === key;
      card.hidden = !match;
      if (match) shown += 1;
    });
    if (empty) empty.hidden = shown !== 0;
    if (updateHash) {
      var base = location.pathname + location.search;
      if (key === "all") {
        history.replaceState(null, "", base);
      } else {
        history.replaceState(null, "", base + "#" + key);
      }
    }
  };

  chips.forEach(function (chip) {
    chip.addEventListener("click", function () {
      apply(chip.getAttribute("data-filter"), true);
    });
  });

  var initial = (location.hash || "").replace("#", "");
  var known = chips.map(function (c) {
    return c.getAttribute("data-filter");
  });
  if (initial && known.indexOf(initial) !== -1) apply(initial, false);
})();
