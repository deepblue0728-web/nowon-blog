#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nowon-blog 정적 사이트 빌더.

content/*.md (YAML 앞부분 + 본문) 을 읽어
  index.html · posts/<slug>.html · rss.xml · sitemap.xml · 404.html
을 만듭니다. 표준 라이브러리만 씁니다.

    python3 tools/build.py            # 사이트 생성
    python3 tools/build.py --check    # 생성만 하고 커밋 가능 여부만 확인

글을 추가하려면 content/ 에 파일 하나를 더 넣고 다시 돌리면 됩니다.
"""
from __future__ import annotations

import html
import json
import os
import re
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")

SITE_URL = "https://deepblue0728-web.github.io/nowon-blog/"
SITE_NAME = "노원 (NoOne)"
SITE_DESC = "일과 조직, 도구와 사고, 그리고 실패에 대하여 쓰는 노원 (NoOne)의 에세이 아카이브."
AUTHOR = "노원 (NoOne)"
KST = timezone(timedelta(hours=9))

# 공개 페이지에 남으면 안 되는 형식 정보 (개인정보 보호 — 이름·소속 같은 값은 원고 단계에서 다룬다)
LEAK_PATTERNS = [
    ("휴대전화", re.compile(r"01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}")),
    ("이메일", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")),
    ("주민등록번호", re.compile(r"\d{6}[-\s]?[1-4]\d{6}")),
    ("계좌 언급", re.compile(r"계좌\s*번호|입금\s*계좌")),
]

CAT_KEY = {"에세이 · 사유": "essay", "창작과 시스템": "system"}
CAT_ORDER = ["에세이 · 사유", "창작과 시스템"]


# ── 원고 읽기 ────────────────────────────────────────────────
def parse_post(path):
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    if not text.startswith("---\n"):
        raise SystemExit(f"front matter 없음: {path}")
    fm_raw, body = text[4:].split("\n---\n", 1)
    meta = {}
    for line in fm_raw.split("\n"):
        if not line.strip():
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()
    post = {
        "slug": meta["slug"],
        "issue": int(meta["issue"]),
        "title": meta["title"],
        "date": meta["date"],
        "category": meta["category"],
        "cover": meta["cover"],
        "excerpt": meta["excerpt"],
        "minutes": int(meta["minutes"]),
        "chars": int(meta["chars"]),
        "body": body.strip("\n"),
    }
    post["cat_key"] = CAT_KEY.get(post["category"], "etc")
    post["url"] = f"posts/{post['slug']}.html"
    post["abs_url"] = SITE_URL + post["url"]
    return post


def load_posts():
    posts = [parse_post(os.path.join(CONTENT, f))
             for f in sorted(os.listdir(CONTENT)) if f.endswith(".md")]
    posts.sort(key=lambda p: p["issue"], reverse=True)
    return posts


# ── 본문 변환 ────────────────────────────────────────────────
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s


def blocks_to_html(body):
    out, i = [], 0
    blocks = [b for b in body.split("\n\n") if b.strip()]
    for block in blocks:
        lines = block.split("\n")
        first = lines[0]
        if first.startswith("## "):
            out.append(f"    <h2>{inline(first[3:].strip())}</h2>")
        elif first.startswith("> "):
            quoted = " ".join(l[2:].strip() if l.startswith("> ") else l.strip() for l in lines)
            out.append(f"    <blockquote><p>{inline(quoted)}</p></blockquote>")
        elif first.strip() == "― NoOne":
            out.append('    <p class="sign">― NoOne</p>')
        else:
            text = " ".join(l.strip() for l in lines)
            out.append(f"    <p>{inline(text)}</p>")
        i += 1
    return "\n".join(out)


def ko_date(iso):
    y, m, d = iso.split("-")
    return f"{y}년 {int(m)}월 {int(d)}일"


def dot_date(iso):
    return iso.replace("-", ".")


# ── 공통 조각 ────────────────────────────────────────────────
def asset_version(rel):
    """파일 내용 해시 8자 — 고칠 때마다 브라우저 캐시가 자동으로 갱신된다."""
    import hashlib
    path = os.path.join(ROOT, rel)
    try:
        data = open(path, "rb").read()
    except OSError:
        return "0"
    return hashlib.md5(data).hexdigest()[:8]


CSS_V = None
JS_V = None


def head(title, desc, canonical, prefix="", og_type="website", og_image=None):
    og_image = og_image or (SITE_URL + "assets/img/og.jpg")
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="author" content="{AUTHOR}">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#0D0F12">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{html.escape(title)}">
<meta property="og:description" content="{html.escape(desc)}">
<meta property="og:url" content="{canonical}">
<meta property="og:image" content="{og_image}">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{prefix}assets/img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{prefix}assets/img/apple-touch-icon.png">
<link rel="alternate" type="application/rss+xml" title="{SITE_NAME} · RSS" href="{prefix}rss.xml">
<link rel="preload" href="{prefix}assets/fonts/pretendard.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="{prefix}assets/fonts/serif.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{prefix}assets/site.css?v={CSS_V}">"""


def header(prefix=""):
    return f"""<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="site-head">
  <div class="inner">
    <a class="brand" href="{prefix}index.html">
      <span class="brand-name">노원</span><span class="brand-en">NoOne</span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{prefix}index.html#archive">글</a>
      <a href="{prefix}index.html#about">소개</a>
      <a href="{prefix}rss.xml">RSS</a>
    </nav>
  </div>
</header>"""


def footer(prefix=""):
    year = datetime.now(KST).year
    return f"""<footer class="site-foot">
  <div class="inner">
    <p class="foot-brand">노원 <span>(NoOne)</span></p>
    <p class="foot-note">© {year} 노원 (NoOne). 이 블로그의 글과 이미지의 저작권은 글쓴이에게 있습니다.</p>
    <a class="foot-rss" href="{prefix}rss.xml">RSS 구독</a>
  </div>
</footer>"""


# ── index.html ──────────────────────────────────────────────
def build_index(posts):
    total = len(posts)
    counts = {c: sum(1 for p in posts if p["category"] == c) for c in CAT_ORDER}
    latest = posts[0]

    chips = [
        f'<button class="chip is-on" type="button" data-filter="all" aria-pressed="true">전체 <span>{total}</span></button>'
    ]
    for c in CAT_ORDER:
        if counts.get(c):
            chips.append(
                f'<button class="chip" type="button" data-filter="{CAT_KEY[c]}" aria-pressed="false">'
                f'{c} <span>{counts[c]}</span></button>'
            )

    cards = []
    for p in posts:
        cards.append(f"""      <li class="card" data-cat="{p['cat_key']}">
        <a href="{p['url']}">
          <div class="card-media">
            <img src="{p['cover']}" alt="" width="1200" height="750" loading="lazy">
            <span class="card-no">{p['issue']:02d}</span>
          </div>
          <div class="card-body">
            <p class="card-meta"><span class="cat">{p['category']}</span><time datetime="{p['date']}">{dot_date(p['date'])}</time></p>
            <h3 class="card-title">{html.escape(p['title'])}</h3>
            <p class="card-excerpt">{html.escape(p['excerpt'])}</p>
            <p class="card-foot"><span>읽기 {p['minutes']}분</span><span class="arrow">→</span></p>
          </div>
        </a>
      </li>""")

    stats = [f'<li><strong>{total}</strong>편의 글</li>']
    for c in CAT_ORDER:
        if counts.get(c):
            short = c.split(" · ")[0]
            stats.append(f'<li><strong>{counts[c]}</strong>{short}</li>')
    stats.append(f'<li><strong>{dot_date(latest["date"])[5:]}</strong>최근 발행</li>')

    doc = f"""<!doctype html>
<html lang="ko">
<head>
{head(f"{SITE_NAME} — 에세이 아카이브", SITE_DESC, SITE_URL)}
</head>
<body>
{header()}
<main id="main">
  <section class="hero">
    <img class="hero-img" src="assets/img/hero.jpg" alt="" width="1536" height="640">
    <div class="hero-inner">
      <p class="eyebrow">Essay Archive · 2026</p>
      <h1 class="hero-title">노원 <span>(NoOne)</span></h1>
      <p class="hero-lede">일과 조직, 도구와 사고, 그리고 실패에 대하여.<br>위로 대신 다음에 할 일을 남깁니다.</p>
      <div class="hero-actions">
        <a class="btn btn-solid" href="#archive">글 읽기</a>
        <a class="btn btn-ghost" href="rss.xml">RSS 구독</a>
      </div>
    </div>
  </section>

  <section class="about" id="about">
    <div class="inner about-grid">
      <img class="avatar" src="assets/img/avatar.jpg" alt="노원 (NoOne) 표식" width="112" height="112">
      <div class="about-copy">
        <h2 class="h-section">노원 <span class="h-dim">(NoOne)</span></h2>
        <p>조직에서 일하며 배운 것, 도구에 맡겼다가 잃은 것, 실패를 읽는 방식에 대해 씁니다.
        미화 없이 근거를 붙이고, 위로 대신 다음에 할 일을 남기는 쪽으로 씁니다.</p>
        <p>월·수·금 저녁에 한 편씩 올립니다. 새 글은 <a class="link" href="rss.xml">RSS</a>로 받아 볼 수 있습니다.</p>
        <ul class="stats">
          {''.join(stats)}
        </ul>
      </div>
    </div>
  </section>

  <section class="archive" id="archive">
    <div class="inner">
      <div class="archive-head">
        <h2 class="h-section">글</h2>
        <div class="filters" role="group" aria-label="카테고리 필터">
          {''.join(chips)}
        </div>
      </div>
      <ol class="cards">
{chr(10).join(cards)}
      </ol>
      <p class="empty" hidden>이 카테고리의 글은 아직 없습니다.</p>
    </div>
  </section>
</main>
{footer()}
<script src="assets/site.js?v={JS_V}" defer></script>
</body>
</html>
"""
    return doc


# ── posts/<slug>.html ───────────────────────────────────────
def build_post(post, posts):
    idx = posts.index(post)
    newer = posts[idx - 1] if idx > 0 else None
    older = posts[idx + 1] if idx + 1 < len(posts) else None

    nav = []
    if older:
        nav.append(f"""      <a class="nav-card prev" href="{older['slug']}.html">
        <span class="k">← 이전 글 · {older['issue']:02d}호</span>
        <strong>{html.escape(older['title'])}</strong>
      </a>""")
    else:
        nav.append('      <span class="nav-card is-empty" aria-hidden="true"></span>')
    if newer:
        nav.append(f"""      <a class="nav-card next" href="{newer['slug']}.html">
        <span class="k">다음 글 · {newer['issue']:02d}호 →</span>
        <strong>{html.escape(newer['title'])}</strong>
      </a>""")
    else:
        nav.append('      <span class="nav-card is-empty" aria-hidden="true"></span>')

    ld = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post["title"],
        "datePublished": post["date"],
        "dateModified": post["date"],
        "inLanguage": "ko",
        "articleSection": post["category"],
        "wordCount": post["chars"],
        "author": {"@type": "Person", "name": "노원", "alternateName": "NoOne"},
        "publisher": {"@type": "Person", "name": "노원", "alternateName": "NoOne"},
        "mainEntityOfPage": post["abs_url"],
        "image": SITE_URL + post["cover"],
    }
    ld_json = json.dumps(ld, ensure_ascii=False, indent=None)

    doc = f"""<!doctype html>
<html lang="ko">
<head>
{head(f"{post['title']} — {SITE_NAME}", post['excerpt'], post['abs_url'], prefix="../", og_type="article", og_image=SITE_URL + post['cover'])}
<script type="application/ld+json">{ld_json}</script>
</head>
<body>
{header("../")}
<main id="main">
  <article class="post">
    <header class="post-head">
      <p class="post-kicker"><span class="cat">{post['category']}</span><span class="sep">·</span><span>{post['issue']:02d}호</span></p>
      <h1 class="post-title">{html.escape(post['title'])}</h1>
      <p class="post-meta"><time datetime="{post['date']}">{ko_date(post['date'])}</time><span class="sep">·</span><span>{post['chars']:,}자</span><span class="sep">·</span><span>약 {post['minutes']}분</span></p>
    </header>
    <figure class="post-cover">
      <img src="../{post['cover']}" alt="" width="1200" height="675">
    </figure>
    <div class="prose">
{blocks_to_html(post['body'])}
    </div>
    <nav class="post-nav" aria-label="다른 글">
{chr(10).join(nav)}
    </nav>
    <div class="post-foot">
      <a class="btn btn-ghost" href="../index.html">홈으로</a>
      <a class="btn btn-ghost" href="../index.html#archive">글 목록</a>
    </div>
  </article>
</main>
{footer("../")}
<script src="../assets/site.js?v={JS_V}" defer></script>
</body>
</html>
"""
    return doc


# ── rss.xml · sitemap.xml · 404 ─────────────────────────────
def rfc822(iso):
    d = datetime.strptime(iso, "%Y-%m-%d").replace(hour=9, tzinfo=KST)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0900")


def build_rss(posts):
    items = []
    for p in posts:
        items.append(f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{p['abs_url']}</link>
      <guid isPermaLink="true">{p['abs_url']}</guid>
      <category>{html.escape(p['category'])}</category>
      <dc:creator>노원 (NoOne)</dc:creator>
      <pubDate>{rfc822(p['date'])}</pubDate>
      <description>{html.escape(p['excerpt'])}</description>
    </item>""")
    latest = rfc822(posts[0]["date"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/">
  <channel>
    <title>노원 (NoOne)</title>
    <link>{SITE_URL}</link>
    <description>{html.escape(SITE_DESC)}</description>
    <language>ko</language>
    <lastBuildDate>{latest}</lastBuildDate>
    <atom:link href="{SITE_URL}rss.xml" rel="self" type="application/rss+xml"/>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build_sitemap(posts):
    urls = [f"  <url><loc>{SITE_URL}</loc><lastmod>{datetime.now(KST):%Y-%m-%d}</lastmod><priority>1.0</priority></url>"]
    for p in posts:
        urls.append(f"  <url><loc>{p['abs_url']}</loc><lastmod>{p['date']}</lastmod><priority>0.8</priority></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls) + "\n</urlset>\n")


def build_404():
    # 404 는 어떤 경로에서도 응답하므로 상대 경로 대신 사이트 절대 경로를 쓴다
    p404 = "/nowon-blog/"
    return f"""<!doctype html>
<html lang="ko">
<head>
{head(f"찾을 수 없는 페이지 — {SITE_NAME}", "요청한 페이지를 찾을 수 없습니다.", SITE_URL + "404.html", prefix=p404)}
</head>
<body>
{header(p404)}
<main id="main" class="notfound">
  <div class="inner">
    <p class="eyebrow">404</p>
    <h1 class="h-section">찾을 수 없는 페이지입니다</h1>
    <p class="muted">주소가 바뀌었거나, 아직 쓰지 않은 글일 수 있습니다.</p>
    <p><a class="btn btn-solid" href="/nowon-blog/">홈으로</a></p>
  </div>
</main>
{footer(p404)}
</body>
</html>
"""


def main():
    global CSS_V, JS_V
    CSS_V = asset_version("assets/site.css")
    JS_V = asset_version("assets/site.js")
    posts = load_posts()
    if not posts:
        raise SystemExit("content/ 에 글이 없습니다")

    os.makedirs(os.path.join(ROOT, "posts"), exist_ok=True)
    wrote = []

    def dump(rel, text):
        path = os.path.join(ROOT, rel)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        wrote.append(rel)

    dump("index.html", build_index(posts))
    for p in posts:
        dump(f"posts/{p['slug']}.html", build_post(p, posts))
    dump("rss.xml", build_rss(posts))
    dump("sitemap.xml", build_sitemap(posts))
    dump("404.html", build_404())

    # 누출 점검: 연락처·계좌 같은 형식 정보가 공개 페이지에 남지 않았는지
    for rel in wrote:
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        for name, rx in LEAK_PATTERNS:
            if rx.search(text):
                raise SystemExit(f"leak guard: {name} in {rel}")

    print(f"built {len(posts)} posts → " + ", ".join(wrote))
    for p in posts:
        print(f"  {p['issue']:02d}호 {p['category']:<8} {p['date']} {p['title']}")


if __name__ == "__main__":
    main()
