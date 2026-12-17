#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""nowon-blog 정적 사이트 빌더.

content/*.md (YAML 앞부분 + 본문) 을 읽어
  index.html · posts/<slug>.html · search.html · search.json
  rss.xml · sitemap.xml · 404.html
을 만듭니다. 표준 라이브러리만 씁니다(Pillow는 있으면 이미지 크기를 읽는 데만).

    python3 tools/build.py            # 사이트 생성
    python3 tools/build.py --check    # 임시 폴더에서만 생성해 보고 결과만 확인

검색엔진 소유확인·계측 설정은 저장소 루트의 `site.config.json` 에 넣거나
같은 이름의 환경변수로 넘깁니다. 비어 있으면 해당 태그를 만들지 않습니다.

    {
      "google_site_verification": "…",   # GSC HTML 태그 인증 값(content만)
      "naver_site_verification": "…",    # 네이버 서치어드바이저 메타 인증 값
      "goatcounter": "nowon",            # 예: nowon.goatcounter.com — 쿠키 없는 방문 계측
      "utterances_repo": "owner/repo"    # utterances 앱을 저장소에 설치한 뒤에만
    }

글을 추가하려면 content/ 에 파일 하나를 더 넣고 다시 돌리면 됩니다.
본문 문법: `## 소제목`, `> 인용구`, `- 목록`, `![설명](assets/img/x.jpg)`,
`::: memo 제목` … `:::` (남겨 둘 체크리스트 상자), `― NoOne` (서명).
"""
from __future__ import annotations

import html
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content")
CONFIG_PATH = os.path.join(ROOT, "site.config.json")

SITE_URL = "https://deepblue0728-web.github.io/nowon-blog/"
SITE_NAME = "노원 (NoOne)"
SITE_DESC = ("삶과 본질에 대한 사유, 그리고 한 아이와 함께 건너는 일상의 단상. "
             "이름도 나이도 밝히지 않고 오래 남는 문장만 적는 노원 (NoOne)의 에세이 아카이브.")
AUTHOR = "노원 (NoOne)"
KST = timezone(timedelta(hours=9))

# 사유의 갈래 — 철학·사유 단일 축. 글이 아직 없는 갈래도 자리를 비워 두고 필터에 세운다.
CAT_ORDER = ["인생과 본질", "사회와 구조", "짧은 단상", "아이와 나날"]
CAT_KEY = {"인생과 본질": "essence", "사회와 구조": "structure", "짧은 단상": "note", "아이와 나날": "child"}
CAT_NOTE = {
    "인생과 본질": "살아가는 이유와 방향",
    "사회와 구조": "사람과 조직이 굴러가는 방식",
    "짧은 단상": "문장 하나로 남기는 생각",
    "아이와 나날": "한 아이와 함께 건너는 일상",
}

# 발행 번호를 다시 매기며 옮긴 글의 옛 주소 — 깨진 링크 대신 새 주소로 넘긴다.
REDIRECTS = {
    "02-ai-thinking-gap": "../index.html",
    "03-anatomy-of-failure": "02-anatomy-of-failure.html",
    "04-stand-out-without-noise": "03-stand-out-without-noise.html",
    "05-why-hustle-feels-empty": "04-why-hustle-feels-empty.html",
}

# 공개 페이지에 남으면 안 되는 형식 정보 (개인정보 보호 — 이름·소속 같은 값은 원고 단계에서 다룬다)
LEAK_PATTERNS = [
    ("휴대전화", re.compile(r"01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}")),
    ("이메일", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]{2,}")),
    ("주민등록번호", re.compile(r"\d{6}[-\s]?[1-4]\d{6}")),
    ("계좌 언급", re.compile(r"계좌\s*번호|입금\s*계좌")),
]

CONFIG_DEFAULTS = {
    "google_site_verification": "",
    "naver_site_verification": "",
    "goatcounter": "",
    "utterances_repo": "",
}


def load_config():
    cfg = dict(CONFIG_DEFAULTS)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as fh:
            cfg.update({k: v for k, v in json.load(fh).items() if k in CONFIG_DEFAULTS})
    except (OSError, ValueError):
        pass
    for key in CONFIG_DEFAULTS:
        env = os.environ.get(key.upper())
        if env:
            cfg[key] = env.strip()
    return cfg


CONFIG = load_config()


# ── 원고 읽기 ────────────────────────────────────────────────
def _split_tags(raw):
    raw = raw.strip().strip("[]")
    parts = raw.split(",")
    tags, seen = [], set()
    for part in parts:
        tag = part.strip().strip("\"'")
        if tag and tag not in seen:
            seen.add(tag)
            tags.append(tag)
    return tags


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
    body = body.strip("\n")
    post = {
        "slug": meta["slug"],
        "issue": int(meta["issue"]),
        "title": meta["title"],
        "date": meta["date"],
        "category": meta["category"],
        "cover": meta["cover"],
        "excerpt": meta["excerpt"],
        "description": meta.get("description") or meta["excerpt"],
        "tags": _split_tags(meta.get("tags", "")),
        "body": body,
    }
    post["cat_key"] = CAT_KEY.get(post["category"], "etc")
    if post["category"] not in CAT_ORDER:
        raise SystemExit(f"알 수 없는 갈래: {post['category']} ({path}) — CAT_ORDER 중 하나로 적으세요")
    post["url"] = f"posts/{post['slug']}.html"
    post["abs_url"] = SITE_URL + post["url"]
    post["chars"] = syllables(re.sub(r"[#>*!\[\]()\-:]|assets/\S+", "", body))
    post["minutes"] = max(1, round(post["chars"] / 500))
    return post


def load_posts(content_dir=None):
    content_dir = content_dir or CONTENT
    posts = [parse_post(os.path.join(content_dir, f))
             for f in sorted(os.listdir(content_dir)) if f.endswith(".md")]
    posts.sort(key=lambda p: p["issue"], reverse=True)
    return posts


# ── 본문 변환 ────────────────────────────────────────────────
def inline(s):
    s = html.escape(s, quote=False)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[(.+?)\]\((https?://[^\s)]+)\)", r'<a class="link" href="\2">\1</a>', s)
    return s


IMG_RX = re.compile(r"^!\[(.*?)\]\((\S+?)\)$")


def image_size(rel):
    """이미지의 실제 픽셀 크기. Pillow가 없으면 None."""
    try:
        from PIL import Image
    except Exception:
        return None
    path = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
    try:
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def picture(rel, prefix="", alt="", sizes="", loading="lazy", cls=""):
    """<picture> — WebP가 있으면 먼저 보내고 JPEG로 받쳐 준다. 폭 720 변형도 함께."""
    base = rel[:-4] if rel.lower().endswith((".jpg", ".jpeg")) else rel
    webp = base + ".webp"
    webp720 = base + "-720.webp"
    jpg720 = base + "-720.jpg"
    have = lambda p: os.path.exists(os.path.join(ROOT, p))
    sizes_attr = f' sizes="{sizes}"' if sizes else ""
    dims = image_size(rel)
    size_attr = f' width="{dims[0]}" height="{dims[1]}"' if dims else ""
    load = ' loading="eager" fetchpriority="high"' if loading == "eager" else f' loading="{loading}" decoding="async"'
    cls_attr = f' class="{cls}"' if cls else ""
    if have(webp):
        srcset = []
        if have(webp720):
            srcset.append(f"{prefix}{webp720} 720w")
        srcset.append(f"{prefix}{webp} {dims[0] if dims else 1344}w")
        src = f'<source type="image/webp" srcset="{", ".join(srcset)}"{sizes_attr}>'
    else:
        src = ""
    fallback = f"{prefix}{rel}"
    return (f'<picture>{src}<img src="{fallback}" alt="{html.escape(alt)}"{size_attr}{load}{cls_attr}></picture>')


def blocks_to_html(body, prefix=""):
    out, headings = [], []
    blocks = [b for b in body.split("\n\n") if b.strip()]
    i = 0
    while i < len(blocks):
        block = blocks[i].strip("\n").rstrip()
        lines = block.split("\n")
        first = lines[0]
        if first.startswith("::: "):
            head_line = first[4:].strip()
            head_type, _, rest = head_line.partition(" ")
            label = rest.strip() if head_type in ("memo", "note", "check") and rest.strip() else head_line
            chunks = [l.strip() for l in lines[1:] if l.strip()]
            i += 1
            while i < len(blocks):
                closed = False
                for line in blocks[i].split("\n"):
                    text = line.strip()
                    if text == ":::":
                        closed = True
                        break
                    if text:
                        chunks.append(text)
                i += 1
                if closed:
                    break
            items = [c[2:].strip() if c.startswith(("- ", "* ")) else c for c in chunks]
            lis = "\n".join(f"      <li>{inline(t)}</li>" for t in items)
            out.append(
                '    <aside class="memo">\n'
                f'      <p class="memo-title">{inline(label)}</p>\n'
                f"      <ul>\n{lis}\n      </ul>\n"
                "    </aside>"
            )
            continue
        elif first.startswith("## "):
            num = len(headings) + 1
            title = first[3:].strip()
            heads = re.sub(r"^\d+\.\s*", "", title)
            headings.append({"id": f"sec-{num}", "title": heads})
            out.append(f'    <h2 id="sec-{num}">{inline(title)}</h2>')
        elif first.startswith("> "):
            quoted = " ".join(l[2:].strip() if l.startswith("> ") else l.strip() for l in lines)
            out.append(f"    <blockquote><p>{inline(quoted)}</p></blockquote>")
        elif first.strip() == "― NoOne":
            out.append('    <p class="sign">― NoOne</p>')
        elif IMG_RX.match(first.strip()):
            m = IMG_RX.match(first.strip())
            alt, src = m.group(1), m.group(2)
            out.append(f'    <figure class="prose-figure">{picture(src, prefix, alt=alt, sizes="(min-width: 700px) 684px, 100vw")}</figure>')
        elif all(l.startswith(("- ", "* ")) for l in lines if l.strip()):
            lis = "\n".join(f"      <li>{inline(l[2:].strip())}</li>" for l in lines if l.strip())
            out.append(f"    <ul>\n{lis}\n    </ul>")
        elif re.match(r"^\d+\.\s", first.strip()):
            lis = "\n".join(f"      <li>{inline(re.sub(r'^\d+\.\s*', '', l.strip()))}</li>"
                            for l in lines if l.strip())
            out.append(f"    <ol>\n{lis}\n    </ol>")
        else:
            text = " ".join(l.strip() for l in lines)
            out.append(f"    <p>{inline(text)}</p>")
        i += 1
    rendered = "\n".join(out)
    stray = re.search(r"<p>(#{1,6}\s|:::)", rendered)
    if stray:
        raise SystemExit(f"본문 문법 오류 — 문단으로 나온 제목/상자 표시: {stray.group(0)!r}")
    return rendered, headings


def syllables(s):
    return sum(1 for ch in s if not ch.isspace())


def ko_date(iso):
    y, m, d = iso.split("-")
    return f"{y}년 {int(m)}월 {int(d)}일"


def dot_date(iso):
    return iso.replace("-", ".")


# ── 공통 조각 ────────────────────────────────────────────────
def asset_version(rel):
    """파일 내용 해시 8자 — 고칠 때마다 브라우저 캐시가 자동으로 갱신된다."""
    import hashlib
    try:
        data = open(os.path.join(ROOT, rel), "rb").read()
    except OSError:
        return "0"
    return hashlib.md5(data).hexdigest()[:8]


CSS_V = None
JS_V = None


def verification_meta():
    lines = []
    g = CONFIG.get("google_site_verification", "")
    n = CONFIG.get("naver_site_verification", "")
    if g:
        lines.append(f'<meta name="google-site-verification" content="{html.escape(g)}">')
    if n:
        lines.append(f'<meta name="naver-site-verification" content="{html.escape(n)}">')
    if not g or not n:
        missing = [name for name, val in (("google-site-verification", g), ("naver-site-verification", n)) if not val]
        lines.append(f"<!-- 소유확인 메타 슬롯: {', '.join(missing)} 값이 site.config.json 에 비어 있어 생략됨 -->")
    return "\n".join(lines)


def analytics_snippet():
    code = CONFIG.get("goatcounter", "")
    if not code:
        return ""
    return (f'<script data-goatcounter="https://{code}.goatcounter.com/count" '
            'async src="//gc.zgo.at/count.js"></script>')


def head(title, desc, canonical, prefix="", og_type="website", og_image=None):
    og_image = og_image or (SITE_URL + "assets/img/og.jpg")
    return f"""<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script>(function(){{try{{if(localStorage.getItem("nowon-theme")==="dark")document.documentElement.setAttribute("data-theme","dark");}}catch(e){{}}}})();</script>
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc)}">
<meta name="author" content="{AUTHOR}">
<meta name="color-scheme" content="light dark">
<link rel="canonical" href="{canonical}">
<meta name="theme-color" content="#FAF8F5">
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
<link rel="stylesheet" href="{prefix}assets/site.css?v={CSS_V}">
{analytics_snippet()}"""


def header(prefix=""):
    return f"""<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="site-head">
  <div class="inner">
    <a class="brand" href="{prefix}index.html">
      <span class="brand-name">노원</span><span class="brand-en">NO ONE</span>
    </a>
    <nav class="site-nav" aria-label="주요 메뉴">
      <a href="{prefix}index.html#archive">글</a>
      <a class="nav-about" href="{prefix}index.html#about">소개</a>
      <a class="nav-search" href="{prefix}search.html" aria-label="글 검색">검색</a>
      <a class="nav-rss" href="{prefix}rss.xml">RSS</a>
      <button class="theme-toggle" type="button" data-theme-toggle aria-pressed="false" aria-label="어두운 화면으로 보기" title="어두운 화면으로 보기">
        <svg class="i-moon" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M20.5 14.6A8.7 8.7 0 0 1 9.4 3.5 8.7 8.7 0 1 0 20.5 14.6z"/></svg>
        <svg class="i-sun" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><circle cx="12" cy="12" r="4.1"/><path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.4 5.4l1.6 1.6M17 17l1.6 1.6M18.6 5.4L17 7M7 17l-1.6 1.6"/></svg>
      </button>
    </nav>
  </div>
</header>"""


def footer(prefix=""):
    year = datetime.now(KST).year
    return f"""<footer class="site-foot">
  <div class="inner">
    <p class="foot-brand">노원 <span>(NoOne)</span></p>
    <p class="foot-note">이름도 나이도 밝히지 않습니다. 삶과 본질, 그리고 한 아이와 건너는 일상의 단상.</p>
    <a class="foot-rss" href="{prefix}rss.xml">RSS 구독</a>
    <p class="foot-copy">© {year} 노원 (NoOne). 이 블로그의 글과 그림의 저작권은 글쓴이에게 있습니다.</p>
  </div>
</footer>"""


def website_ld(posts):
    graph = [
        {
            "@type": "WebSite",
            "@id": SITE_URL + "#website",
            "url": SITE_URL,
            "name": SITE_NAME,
            "alternateName": "NoOne",
            "description": SITE_DESC,
            "inLanguage": "ko",
            "publisher": {"@id": SITE_URL + "#person"},
            "potentialAction": {
                "@type": "SearchAction",
                "target": {"@type": "EntryPoint", "urlTemplate": SITE_URL + "search.html?q={search_term_string}"},
                "query-input": "required name=search_term_string",
            },
        },
        {
            "@type": "Person",
            "@id": SITE_URL + "#person",
            "name": "노원",
            "alternateName": "NoOne",
            "url": SITE_URL,
            "description": "이름도 나이도 밝히지 않고, 삶과 본질에 대하여 쓰는 필명 작가.",
        },
        {
            "@type": "Blog",
            "@id": SITE_URL + "#blog",
            "url": SITE_URL,
            "name": SITE_NAME,
            "description": SITE_DESC,
            "inLanguage": "ko",
            "author": {"@id": SITE_URL + "#person"},
            "publisher": {"@id": SITE_URL + "#person"},
            "blogPost": [
                {"@type": "BlogPosting", "headline": p["title"], "url": p["abs_url"], "datePublished": p["date"]}
                for p in posts
            ],
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)


def post_ld(post):
    graph = [
        {
            "@type": "BlogPosting",
            "@id": post["abs_url"] + "#post",
            "headline": post["title"],
            "description": post["description"],
            "datePublished": post["date"],
            "dateModified": post["date"],
            "inLanguage": "ko",
            "articleSection": post["category"],
            "keywords": ", ".join(post["tags"]),
            "wordCount": post["chars"],
            "timeRequired": f"PT{post['minutes']}M",
            "author": {"@type": "Person", "name": "노원", "alternateName": "NoOne", "url": SITE_URL},
            "publisher": {"@type": "Person", "name": "노원", "alternateName": "NoOne", "url": SITE_URL},
            "mainEntityOfPage": {"@type": "WebPage", "@id": post["abs_url"]},
            "image": [SITE_URL + post["cover"]],
            "isPartOf": {"@id": SITE_URL + "#blog"},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "노원 (NoOne)", "item": SITE_URL},
                {"@type": "ListItem", "position": 2, "name": post["category"], "item": SITE_URL + "index.html#archive"},
                {"@type": "ListItem", "position": 3, "name": post["title"]},
            ],
        },
    ]
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False)


def tag_links(post, prefix=""):
    tags = [t for t in post["tags"] if t not in ("노원", "NoOne")]
    if not tags:
        return ""
    items = "".join(
        f'<a class="tag" href="{prefix}index.html?tag={html.escape(t, quote=True)}#archive">{html.escape(t)}</a>'
        for t in tags
    )
    return f'<p class="tag-row">{items}</p>'


def card(post):
    tags = "|".join(post["tags"])
    return f"""      <li class="card" data-cat="{post['cat_key']}" data-tags="{html.escape(tags, quote=True)}">
        <a href="{post['url']}">
          <div class="card-media">
            {picture(post['cover'], alt="", sizes="(min-width: 1040px) 340px, (min-width: 660px) 45vw, 92vw")}
            <span class="card-no">{post['issue']:02d}</span>
          </div>
          <div class="card-body">
            <p class="card-meta"><span class="cat">{post['category']}</span><span class="dot" aria-hidden="true"></span><time datetime="{post['date']}">{dot_date(post['date'])}</time></p>
            <h3 class="card-title">{html.escape(post['title'])}</h3>
            <p class="card-excerpt">{html.escape(post['excerpt'])}</p>
            <p class="card-foot"><span>읽기 {post['minutes']}분</span><span class="arrow">→</span></p>
          </div>
        </a>
      </li>"""


# ── index.html ──────────────────────────────────────────────
def build_index(posts):
    total = len(posts)
    counts = {c: sum(1 for p in posts if p["category"] == c) for c in CAT_ORDER}
    latest = posts[0]

    chips = [
        f'<button class="chip is-on" type="button" data-filter="all" aria-pressed="true">전체 <span>{total}</span></button>'
    ]
    for c in CAT_ORDER:
        n = counts.get(c, 0)
        cls = "chip" if n else "chip is-quiet"
        title = CAT_NOTE.get(c, "") + ("" if n else " — 아직 글이 없습니다")
        chips.append(
            f'<button class="{cls}" type="button" data-filter="{CAT_KEY[c]}" aria-pressed="false" title="{html.escape(title)}">'
            f'{c} <span>{n}</span></button>'
        )

    tag_counts = {}
    for p in posts:
        for t in p["tags"]:
            tag_counts[t] = tag_counts.get(t, 0) + 1
    BRAND_TAGS = {"노원", "NoOne"}
    tag_pairs = [(t, n) for t, n in tag_counts.items() if t not in BRAND_TAGS]
    tag_pairs.sort(key=lambda kv: (-kv[1], kv[0]))
    tag_chips = "".join(
        f'<button class="tag-chip" type="button" data-tag="{html.escape(t, quote=True)}">#{html.escape(t)}'
        f'<span>{n}</span></button>'
        for t, n in tag_pairs[:12]
    )

    cards = "\n".join(card(p) for p in posts)

    stats = [
        f'<li><strong>{total}</strong><span>편의 글</span></li>',
        f'<li><strong>{len(CAT_ORDER)}</strong><span>갈래</span></li>',
        f'<li><strong>{dot_date(latest["date"])[5:]}</strong><span>최근 발행</span></li>',
    ]

    ld = website_ld(posts)

    doc = f"""<!doctype html>
<html lang="ko">
<head>
{head(f"{SITE_NAME} — 사유의 기록", SITE_DESC, SITE_URL)}
<script type="application/ld+json">{ld}</script>
</head>
<body>
{header()}
<main id="main">
  <section class="masthead">
    <div class="masthead-inner">
      <div class="masthead-copy">
        <p class="eyebrow">Essay Archive · 사유의 기록</p>
        <h1 class="masthead-title">노원 <span>(NoOne)</span></h1>
        <p class="masthead-lede">이름도 나이도 밝히지 않는다.<br>다만 삼십 년을 지나며 건진 삶의 문장과 본질만 남긴다.</p>
      </div>
      <figure class="masthead-media">{picture("assets/img/hero.jpg", alt="빛이 드는 문 앞에 홀로 선 사람", sizes="(min-width: 720px) 520px, 100vw", loading="eager")}</figure>
    </div>
  </section>

  <section class="profile" id="about">
    <div class="inner profile-inner">
      <img class="avatar" src="assets/img/avatar.jpg" alt="노원 (NoOne)의 표식 — 먹으로 그린 원 안에 선 한 사람" width="92" height="92" loading="lazy" decoding="async">
      <div class="profile-copy">
        <p class="profile-line">삶과 본질에 대한 사유, 그리고 한 아이와 함께 건너는 일상의 단상.<br>
        사람과 조직, 실패와 속도에 대하여 — 위로 대신 오래 남는 질문을 둡니다.</p>
        <p class="profile-line profile-line-sub">이름도 나이도 밝히지 않고, 월·수·금 저녁에 한 편씩 놓습니다.</p>
      </div>
      <ul class="stats">
        {''.join(stats)}
      </ul>
    </div>
  </section>

  <section class="featured">
    <div class="inner">
      <div class="section-head">
        <h2 class="section-title">대표 글</h2>
        <p class="section-note">가장 최근에 놓은 글</p>
      </div>
      <a class="feature" href="{latest['url']}">
        <figure class="feature-media">
          {picture(latest['cover'], alt="", sizes="(min-width: 960px) 500px, 100vw")}
          <span class="feature-no">{latest['issue']:02d}</span>
        </figure>
        <div class="feature-body">
          <p class="feature-meta"><span class="cat">{latest['category']}</span><span class="dot" aria-hidden="true"></span><time datetime="{latest['date']}">{ko_date(latest['date'])}</time></p>
          <h3 class="feature-title">{html.escape(latest['title'])}</h3>
          <p class="feature-excerpt">{html.escape(latest['excerpt'])}</p>
          <p class="feature-foot"><span>약 {latest['minutes']}분 · {latest['chars']:,}자</span><span class="more">읽기 <span class="arrow">→</span></span></p>
        </div>
      </a>
    </div>
  </section>

  <section class="archive" id="archive">
    <div class="inner">
      <div class="archive-head">
        <div class="archive-title">
          <h2 class="section-title">글</h2>
          <p class="archive-note">인생과 본질, 사회와 구조, 짧은 단상, 그리고 아이와 나날.</p>
        </div>
        <form class="search-form" action="search.html" method="get" role="search">
          <input type="search" name="q" placeholder="글 검색 — 예: 위임, 실패, 공허" aria-label="글 검색어" autocomplete="off">
          <button type="submit" aria-label="검색">검색</button>
        </form>
      </div>
      <div class="filters" role="group" aria-label="갈래 필터">
        {''.join(chips)}
      </div>
      <div class="tag-filters" role="group" aria-label="태그 필터">
        {tag_chips}
      </div>
      <ol class="cards">
{cards}
      </ol>
      <p class="empty" hidden>이 조건에 맞는 글은 아직 없습니다. 곧 채웁니다.</p>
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
def related_posts(post, posts, limit=3):
    def score(other):
        shared = len(set(other["tags"]) & set(post["tags"]))
        return (shared * 2 + (1 if other["category"] == post["category"] else 0), other["issue"])
    candidates = [p for p in posts if p["slug"] != post["slug"]]
    candidates.sort(key=score, reverse=True)
    return candidates[:limit]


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

    body_html, headings = blocks_to_html(post["body"], prefix="../")

    toc = ""
    if len(headings) >= 2:
        items = "".join(f'<li><a href="#{h["id"]}">{html.escape(h["title"])}</a></li>' for h in headings)
        toc = f"""      <aside class="post-toc" aria-label="목차">
        <details open>
          <summary>목차</summary>
          <ol>{items}</ol>
        </details>
      </aside>"""

    related = related_posts(post, posts)
    related_html = ""
    if related:
        items = []
        for r in related:
            items.append(f"""          <li class="rel-card">
            <a href="{r['slug']}.html">
              <span class="k">{r['issue']:02d}호 · {r['category']}</span>
              <strong>{html.escape(r['title'])}</strong>
            </a>
          </li>""")
        related_html = f"""    <section class="related" aria-label="이어 읽기">
      <h2 class="related-head">이어 읽기</h2>
      <ul>
{chr(10).join(items)}
      </ul>
    </section>"""

    repo = CONFIG.get("utterances_repo", "")
    if repo:
        comments = f"""    <section class="comments" aria-label="댓글">
      <h2 class="comments-head">댓글</h2>
      <script src="https://utteranc.es/client.js"
        repo="{html.escape(repo)}"
        issue-term="pathname"
        theme="github-dark"
        crossorigin="anonymous"
        async>
      </script>
    </section>"""
    else:
        comments = """    <section class="comments" aria-label="댓글 안내">
      <div class="comment-note">
        <p>댓글 창은 아직 열지 않았습니다. 지금은 인용하고 싶은 문장이 있으면 <strong>링크 복사</strong>로 가져가시면 됩니다.</p>
        <p>새 글은 <a class="link" href="../rss.xml">RSS</a>로 받아 볼 수 있습니다.</p>
      </div>
    </section>"""

    from urllib.parse import quote
    share_text = quote(post["title"] + " — 노원 (NoOne)")
    x_url = ("https://twitter.com/intent/tweet?text=" + share_text
             + "&amp;url=" + quote(post["abs_url"], safe=""))

    doc = f"""<!doctype html>
<html lang="ko">
<head>
{head(f"{post['title']} · {SITE_NAME}", post['description'], post['abs_url'], prefix="../", og_type="article", og_image=SITE_URL + post['cover'])}
<script type="application/ld+json">{post_ld(post)}</script>
</head>
<body>
<div class="progress" aria-hidden="true"><span></span></div>
{header("../")}
<main id="main">
  <article class="post">
    <header class="post-head">
      <p class="post-kicker"><a class="cat" href="../index.html#archive">{post['category']}</a><span class="sep">·</span><span>{post['issue']:02d}호</span></p>
      <h1 class="post-title">{html.escape(post['title'])}</h1>
      <p class="post-standfirst">{html.escape(post['excerpt'])}</p>
      <p class="post-meta"><time datetime="{post['date']}">{ko_date(post['date'])}</time><span class="sep">·</span><span>약 {post['minutes']}분</span><span class="sep">·</span><span>{post['chars']:,}자</span></p>
    </header>
    <figure class="post-cover">
      {picture(post['cover'], "../", "", sizes="(min-width: 960px) 920px, 100vw", loading="eager")}
    </figure>
    <div class="post-body">
{toc}
      <div class="prose">
{body_html}
      </div>
    </div>
    <div class="post-actions" data-share>
      <button class="share-btn" type="button" data-copy="{html.escape(post['abs_url'], quote=True)}">링크 복사</button>
      <a class="share-btn" href="{x_url}" target="_blank" rel="noopener noreferrer">X로 공유</a>
      <a class="share-btn" href="../rss.xml">RSS 구독</a>
    </div>
{tag_links(post, "../")}
{comments}
{related_html}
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


# ── search.html · search.json ───────────────────────────────
def build_search(posts):
    ld = json.dumps({
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": "글 검색 — 노원 (NoOne)",
        "url": SITE_URL + "search.html",
        "isPartOf": {"@id": SITE_URL + "#website"},
    }, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ko">
<head>
{head("글 검색 — " + SITE_NAME, "노원 (NoOne) 블로그의 글을 제목·태그·본문으로 찾습니다.", SITE_URL + "search.html")}
<meta name="robots" content="noindex, follow">
<script type="application/ld+json">{ld}</script>
</head>
<body>
{header()}
<main id="main" class="search-page">
  <div class="inner">
    <p class="eyebrow">Search</p>
    <h1 class="section-title">글 검색</h1>
    <form class="search-form search-form-lg" action="search.html" method="get" role="search">
      <input type="search" name="q" placeholder="찾는 말을 넣어 보세요 — 예: 위임, 실패, 공허" aria-label="글 검색어" autocomplete="off">
      <button type="submit" aria-label="검색">검색</button>
    </form>
    <p class="search-status" aria-live="polite"></p>
    <ol class="search-results"></ol>
    <p class="search-tags" aria-label="자주 찾는 태그"></p>
  </div>
</main>
{footer()}
<script src="assets/site.js?v={JS_V}" defer></script>
</body>
</html>
"""


def build_search_json(posts):
    data = []
    for p in posts:
        plain = re.sub(r"^#{1,6}\s*", "", p["body"])
        plain = re.sub(r"^>\s*", "", plain, flags=re.M)
        plain = re.sub(r"!\[.*?\]\(\S+?\)", "", plain)
        plain = re.sub(r"[*]{2}", "", plain)
        plain = re.sub(r"\s+", " ", plain).strip()
        data.append({
            "title": p["title"],
            "url": p["url"],
            "issue": p["issue"],
            "date": p["date"],
            "category": p["category"],
            "excerpt": p["excerpt"],
            "tags": p["tags"],
            "text": plain[:1600],
        })
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


# ── rss.xml · sitemap.xml · 404 ─────────────────────────────
def rfc822(iso):
    d = datetime.strptime(iso, "%Y-%m-%d").replace(hour=20, tzinfo=KST)
    return d.strftime("%a, %d %b %Y %H:%M:%S +0900")


def build_rss(posts):
    items = []
    for p in posts:
        body_html, _ = blocks_to_html(p["body"], prefix=SITE_URL)
        body_html = "\n".join(line.strip() for line in body_html.strip().split("\n"))
        items.append(f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{p['abs_url']}</link>
      <guid isPermaLink="true">{p['abs_url']}</guid>
      <category>{html.escape(p['category'])}</category>
      <dc:creator>노원 (NoOne)</dc:creator>
      <pubDate>{rfc822(p['date'])}</pubDate>
      <description>{html.escape(p['description'])}</description>
      <content:encoded><![CDATA[<h1>{html.escape(p['title'])}</h1>
{body_html}
<p><a href="{p['abs_url']}">노원 (NoOne)에서 읽기</a></p>]]></content:encoded>
    </item>""")
    latest = rfc822(posts[0]["date"])
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:content="http://purl.org/rss/1.0/modules/content/">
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
    urls = [f"  <url><loc>{SITE_URL}</loc><lastmod>{posts[0]['date']}</lastmod><changefreq>daily</changefreq><priority>1.0</priority></url>"]
    for p in posts:
        urls.append(f"  <url><loc>{p['abs_url']}</loc><lastmod>{p['date']}</lastmod><changefreq>monthly</changefreq><priority>0.8</priority></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(urls) + "\n</urlset>\n")


def build_redirect(target, canonical):
    """발행 번호를 다시 매기며 옮긴 글 — 옛 주소로 들어와도 새 주소로 넘긴다."""
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>옮긴 글 — {SITE_NAME}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{canonical}">
<meta http-equiv="refresh" content="0; url={target}">
<style>body{{margin:0;padding:16vh 8vw;background:#FAF8F5;color:#18181B;font-family:Apple SD Gothic Neo,"Malgun Gothic",sans-serif;line-height:1.8}}a{{color:#8C3A2E}}</style>
</head>
<body><p>이 글은 <a href="{target}">새 자리</a>로 옮겼습니다.</p></body>
</html>
"""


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
<script src="{p404}assets/site.js?v={JS_V}" defer></script>
</body>
</html>
"""


def build(site_root, content_dir, quiet=False):
    global CSS_V, JS_V, ROOT
    saved_root = ROOT
    ROOT = site_root
    CSS_V = asset_version("assets/site.css")
    JS_V = asset_version("assets/site.js")
    posts = load_posts(content_dir)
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
    dump("search.html", build_search(posts))
    dump("search.json", build_search_json(posts))
    dump("rss.xml", build_rss(posts))
    dump("sitemap.xml", build_sitemap(posts))
    dump("404.html", build_404())
    for slug, target in REDIRECTS.items():
        canonical = SITE_URL if target.startswith("..") else SITE_URL + "posts/" + target
        dump(f"posts/{slug}.html", build_redirect(target, canonical))

    # 누출 점검: 연락처·계좌 같은 형식 정보가 공개 페이지에 남지 않았는지
    for rel in wrote:
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        for name, rx in LEAK_PATTERNS:
            if rx.search(text):
                raise SystemExit(f"leak guard: {name} in {rel}")

    if not quiet:
        print(f"built {len(posts)} posts → " + ", ".join(wrote))
        for p in posts:
            print(f"  {p['issue']:02d}호 {p['category']:<10} {p['date']} {p['chars']:,}자 {p['title']}")
    ROOT = saved_root
    return posts


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    if "--check" in argv:
        with tempfile.TemporaryDirectory() as tmp:
            site = os.path.join(tmp, "site")
            shutil.copytree(ROOT, site, ignore=shutil.ignore_patterns(".git", "posts"))
            build(site, os.path.join(site, "content"))
        print("check ok — 임시 폴더에서만 빌드했습니다(저장소 변경 없음)")
        return 0
    build(ROOT, CONTENT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
