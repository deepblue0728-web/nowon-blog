(function () {
  "use strict";

  // ── 밤/낮 전환 ────────────────────────────────────────────
  var root = document.documentElement;
  var toggles = [].slice.call(document.querySelectorAll("[data-theme-toggle]"));
  var themeMeta = document.querySelector('meta[name="theme-color"]');
  var syncTheme = function () {
    var dark = root.getAttribute("data-theme") === "dark";
    var label = dark ? "밝은 화면으로 보기" : "어두운 화면으로 보기";
    toggles.forEach(function (btn) {
      btn.setAttribute("aria-pressed", dark ? "true" : "false");
      btn.setAttribute("aria-label", label);
      btn.setAttribute("title", label);
    });
    if (themeMeta) themeMeta.setAttribute("content", dark ? "#131311" : "#FAF8F5");
  };
  toggles.forEach(function (btn) {
    btn.addEventListener("click", function () {
      var dark = root.getAttribute("data-theme") === "dark";
      if (dark) root.removeAttribute("data-theme");
      else root.setAttribute("data-theme", "dark");
      try {
        localStorage.setItem("nowon-theme", dark ? "light" : "dark");
      } catch (err) {}
      syncTheme();
    });
  });
  syncTheme();

  // 머리 테두리: 스크롤이 내려가면 살짝 진하게
  var head = document.querySelector(".site-head");
  if (head) {
    var onScroll = function () {
      head.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  // ── 읽기 진행률 ─────────────────────────────────────────
  var progressBar = document.querySelector(".progress span");
  var prose = document.querySelector(".prose");
  if (progressBar && prose) {
    var progressTick = false;
    var paintProgress = function () {
      progressTick = false;
      var box = prose.getBoundingClientRect();
      var start = box.top + window.scrollY;
      var span = box.height - window.innerHeight * 0.55;
      var ratio = span > 0 ? (window.scrollY - start + 90) / span : 0;
      ratio = Math.max(0, Math.min(1, ratio));
      progressBar.style.width = (ratio * 100).toFixed(2) + "%";
    };
    window.addEventListener(
      "scroll",
      function () {
        if (progressTick) return;
        progressTick = true;
        window.requestAnimationFrame(paintProgress);
      },
      { passive: true }
    );
    window.addEventListener("resize", paintProgress);
    paintProgress();
  }

  // ── 목록 필터: 카테고리 + 태그 ─────────────────────────────
  var chips = [].slice.call(document.querySelectorAll(".chip[data-filter]"));
  var tagChips = [].slice.call(document.querySelectorAll(".tag-chip[data-tag]"));
  var cards = [].slice.call(document.querySelectorAll(".card"));
  var empty = document.querySelector(".empty");
  if ((chips.length || tagChips.length) && cards.length) {
    var state = { cat: "all", tag: "" };

    var paint = function (updateUrl) {
      var shown = 0;
      chips.forEach(function (chip) {
        var on = chip.getAttribute("data-filter") === state.cat;
        chip.classList.toggle("is-on", on);
        chip.setAttribute("aria-pressed", on ? "true" : "false");
      });
      tagChips.forEach(function (chip) {
        var on = chip.getAttribute("data-tag") === state.tag;
        chip.classList.toggle("is-on", on);
        chip.setAttribute("aria-pressed", on ? "true" : "false");
      });
      cards.forEach(function (card) {
        var okCat = state.cat === "all" || card.getAttribute("data-cat") === state.cat;
        var tags = (card.getAttribute("data-tags") || "").split("|");
        var okTag = !state.tag || tags.indexOf(state.tag) !== -1;
        var match = okCat && okTag;
        card.hidden = !match;
        if (match) shown += 1;
      });
      if (empty) empty.hidden = shown !== 0;
      if (!updateUrl) return;
      var url = new URL(window.location.href);
      if (state.cat === "all") url.searchParams.delete("cat");
      else url.searchParams.set("cat", state.cat);
      if (!state.tag) url.searchParams.delete("tag");
      else url.searchParams.set("tag", state.tag);
      url.hash = "archive";
      history.replaceState(null, "", url.toString());
    };

    chips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        state.cat = chip.getAttribute("data-filter");
        state.tag = ""; // 카테고리를 고르면 태그 조건은 풀린다("전체"도 포함)
        paint(true);
      });
    });
    tagChips.forEach(function (chip) {
      chip.addEventListener("click", function () {
        var tag = chip.getAttribute("data-tag");
        state.tag = state.tag === tag ? "" : tag;
        state.cat = "all";
        paint(true);
      });
    });

    var params = new URLSearchParams(window.location.search);
    var qTag = params.get("tag");
    var qCat = params.get("cat");
    if (qTag) state.tag = qTag;
    if (qCat && !qTag) state.cat = qCat;
    // 주소로 들어온 태그가 칩 목록(상위 16개)에 없으면 그 자리에 칩을 하나 만든다
    if (state.tag && !tagChips.some(function (chip) {
      return chip.getAttribute("data-tag") === state.tag;
    })) {
      var extra = document.createElement("button");
      extra.type = "button";
      extra.className = "tag-chip";
      extra.setAttribute("data-tag", state.tag);
      extra.textContent = "#" + state.tag;
      tagChips.unshift(extra);
      var group = document.querySelector(".tag-filters");
      if (group) group.insertBefore(extra, group.firstChild);
      extra.addEventListener("click", function () {
        state.tag = state.tag === extra.getAttribute("data-tag") ? "" : extra.getAttribute("data-tag");
        state.cat = "all";
        paint(true);
      });
    }
    if (state.cat !== "all" || state.tag) paint(false);
  }

  // ── 글 목차: 읽는 자리 표시 ────────────────────────────────
  var tocLinks = [].slice.call(document.querySelectorAll(".post-toc a[href^='#']"));
  if (tocLinks.length) {
    var targets = tocLinks
      .map(function (link) {
        return document.getElementById(link.getAttribute("href").slice(1));
      })
      .filter(Boolean);
    var mark = function (id) {
      tocLinks.forEach(function (link) {
        link.classList.toggle("is-active", link.getAttribute("href") === "#" + id);
      });
    };
    var ticking = false;
    var updateToc = function () {
      ticking = false;
      if (!targets.length) return;
      var line = window.scrollY + 140;
      var current = targets[0];
      targets.forEach(function (target) {
        if (target.getBoundingClientRect().top + window.scrollY <= line) current = target;
      });
      mark(current.id);
    };
    window.addEventListener(
      "scroll",
      function () {
        if (ticking) return;
        ticking = true;
        window.requestAnimationFrame(updateToc);
      },
      { passive: true }
    );
    updateToc();
  }

  // ── 링크 복사 ─────────────────────────────────────────────
  var copyButtons = [].slice.call(document.querySelectorAll("[data-copy]"));
  copyButtons.forEach(function (button) {
    button.addEventListener("click", function () {
      var text = button.getAttribute("data-copy");
      var done = function () {
        var old = button.textContent;
        button.textContent = "복사됨";
        button.classList.add("is-done");
        window.setTimeout(function () {
          button.textContent = old;
          button.classList.remove("is-done");
        }, 1600);
      };
      var legacyCopy = function () {
        var box = document.createElement("textarea");
        box.value = text;
        box.setAttribute("readonly", "");
        box.style.position = "fixed";
        box.style.left = "-9999px";
        document.body.appendChild(box);
        box.select();
        var ok = false;
        try {
          ok = document.execCommand("copy");
        } catch (err) {
          ok = false;
        }
        document.body.removeChild(box);
        return ok;
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, function () {
          if (!legacyCopy()) window.prompt("주소를 복사하세요", text);
          else done();
        });
        return;
      }
      if (!legacyCopy()) window.prompt("주소를 복사하세요", text);
      else done();
    });
  });

  // ── 검색 페이지 ───────────────────────────────────────────
  var resultList = document.querySelector(".search-results");
  if (resultList) {
    var status = document.querySelector(".search-status");
    var tagBox = document.querySelector(".search-tags");
    var form = document.querySelector(".search-form");
    var input = form ? form.querySelector("input[name='q']") : null;
    var posts = null;

    var el = function (tag, cls, text) {
      var node = document.createElement(tag);
      if (cls) node.className = cls;
      if (text) node.textContent = text;
      return node;
    };

    var render = function (rows) {
      resultList.textContent = "";
      rows.forEach(function (post) {
        var li = el("li", "search-result");
        var a = el("a");
        a.href = post.url;
        a.appendChild(el("span", "k", post.date.replace(/-/g, ".") + " · " + post.category + " · " + post.issue + "호"));
        a.appendChild(el("strong", "", post.title));
        a.appendChild(el("p", "", post.excerpt));
        li.appendChild(a);
        resultList.appendChild(li);
      });
    };

    var search = function (raw) {
      var query = (raw || "").trim().toLowerCase();
      if (status) {
        status.textContent = query
          ? ""
          : "전체 " + posts.length + "편입니다. 찾는 말을 넣으면 제목·태그·본문에서 찾습니다.";
      }
      if (!query) {
        render(posts.slice().sort(function (a, b) {
          return a.issue < b.issue ? 1 : -1;
        }));
        return;
      }
      var terms = query.split(/\s+/).filter(Boolean);
      var scored = [];
      posts.forEach(function (post) {
        var hay = {
          title: post.title.toLowerCase(),
          tags: post.tags.join(" ").toLowerCase(),
          excerpt: post.excerpt.toLowerCase(),
          text: post.text.toLowerCase()
        };
        var total = 0;
        var matchedAll = true;
        terms.forEach(function (term) {
          var hit = 0;
          if (hay.title.indexOf(term) !== -1) hit += 12;
          if (hay.tags.indexOf(term) !== -1) hit += 7;
          if (hay.excerpt.indexOf(term) !== -1) hit += 4;
          if (hay.text.indexOf(term) !== -1) hit += 2;
          if (!hit) matchedAll = false;
          total += hit;
        });
        if (matchedAll && total) scored.push({ post: post, score: total });
      });
      scored.sort(function (a, b) {
        return b.score - a.score || (a.post.issue < b.post.issue ? 1 : -1);
      });
      render(scored.map(function (row) {
        return row.post;
      }));
      if (status) {
        status.textContent = scored.length
          ? "'" + raw.trim() + "' — " + scored.length + "편 찾음"
          : "'" + raw.trim() + "' 에 맞는 글을 찾지 못했습니다. 다른 말로 해 보세요.";
      }
    };

    fetch("search.json")
      .then(function (res) {
        return res.json();
      })
      .then(function (data) {
        posts = data;
        if (tagBox) {
          var counts = {};
          data.forEach(function (post) {
            post.tags.forEach(function (tag) {
              if (tag === "NoOne" || tag === "노원") return;
              counts[tag] = (counts[tag] || 0) + 1;
            });
          });
          Object.keys(counts)
            .sort(function (a, b) {
              return counts[b] - counts[a] || a.localeCompare(b, "ko");
            })
            .slice(0, 12)
            .forEach(function (tag) {
              var a = el("a", "", "#" + tag);
              a.href = "search.html?q=" + encodeURIComponent(tag);
              tagBox.appendChild(a);
            });
        }
        var params = new URLSearchParams(window.location.search);
        var query = params.get("q") || "";
        if (input) input.value = query;
        search(query);
        if (form) {
          form.addEventListener("submit", function (event) {
            event.preventDefault();
            var value = input ? input.value : "";
            var url = new URL(window.location.href);
            if (value.trim()) url.searchParams.set("q", value.trim());
            else url.searchParams.delete("q");
            history.replaceState(null, "", url.toString());
            search(value);
          });
        }
      })
      .catch(function () {
        if (status) status.textContent = "검색 목록을 불러오지 못했습니다. 잠시 뒤 다시 열어 보세요.";
      });
  }
})();
