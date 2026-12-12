# 노원 (NoOne) — 에세이 아카이브

일과 조직, 도구와 사고, 그리고 실패에 대하여 쓰는 글을 모읍니다.
월·수·금 저녁에 한 편씩 올립니다.

- 블로그: <https://deepblue0728-web.github.io/nowon-blog/>
- RSS: <https://deepblue0728-web.github.io/nowon-blog/rss.xml>

## 구조

```
content/*.md        원고 (앞부분 메타데이터 + 본문 마크다운)
tools/build.py      정적 사이트 빌더
index.html          글 목록 (생성물)
posts/<slug>.html   글 상세 (생성물)
rss.xml sitemap.xml 404.html   (생성물)
assets/             스타일·스크립트·이미지·폰트
```

`index.html`, `posts/`, `rss.xml`, `sitemap.xml`, `404.html` 은 `tools/build.py` 가 만듭니다.
직접 고치지 말고 원고나 빌더를 고친 뒤 다시 생성하세요.

## 글 추가하기

1. `content/` 에 `NN-slug.md` 를 만듭니다.

   ```markdown
   ---
   issue: 4
   slug: 04-slug
   title: 제목
   date: 2026-12-14
   category: 에세이 · 사유
   cover: assets/img/cover-04.jpg
   excerpt: 목록에 보일 한두 문장.
   minutes: 5
   chars: 2100
   ---
   ## 1. 소제목

   본문 문단.
   ```

2. 표지 이미지를 `assets/img/cover-04.jpg` 로 넣습니다(16:10, 가로 1600px 권장).
3. 빌드합니다.

   ```sh
   python3 tools/build.py
   ```

4. 커밋하고 `main` 에 푸시하면 GitHub Pages 가 몇 분 안에 반영합니다.

## 미리 보기

```sh
python3 -m http.server 8000
# http://localhost:8000/
```

## 글과 이미지

이 저장소의 글과 이미지의 저작권은 글쓴이에게 있습니다. 무단 전재를 금합니다.
