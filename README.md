# 노원 (NoOne) — 에세이 아카이브

일과 조직, 도구와 사고, 그리고 실패에 대하여 쓰는 글을 모읍니다.
월·수·금 저녁에 한 편씩 올립니다.

- 블로그: <https://deepblue0728-web.github.io/nowon-blog/>
- RSS(전문): <https://deepblue0728-web.github.io/nowon-blog/rss.xml>

## 구조

```
content/*.md        원고 (앞부분 메타데이터 + 본문 마크다운)
tools/build.py      정적 사이트 빌더
tools/optimize_images.py  표지·카드 이미지 경량화(JPEG + WebP + 720 변형)
site.config.json    검색엔진 소유확인·계측·댓글 설정 (값이 비면 태그를 만들지 않음)
index.html          글 목록 (생성물)
posts/<slug>.html   글 상세 (생성물)
search.html search.json   글 검색 (생성물)
rss.xml sitemap.xml 404.html   (생성물)
assets/             스타일·스크립트·이미지·폰트
```

`index.html`, `posts/`, `search.html`, `search.json`, `rss.xml`, `sitemap.xml`, `404.html` 은
`tools/build.py` 가 만듭니다. 직접 고치지 말고 원고나 빌더를 고친 뒤 다시 생성하세요.

## 글 추가하기

1. `content/` 에 `NN-slug.md` 를 만듭니다.

   ```markdown
   ---
   issue: 5
   slug: 05-slug
   title: 정기결제 확인하는 법 — 명세서에서 새는 돈 4줄 찾기
   date: 2026-12-16
   category: 생활과 구조
   cover: assets/img/cover-05.jpg
   description: 검색 결과에 보일 80~120자 요약. 독자가 얻는 것을 적는다.
   excerpt: 목록 카드에 보일 한두 문장.
   tags: 정기결제, 고정비, 구독관리, 노원, NoOne
   minutes: 5
   chars: 2280
   ---
   ## 1. 소제목

   본문 문단.
   ```

   - `title` 은 검색형으로: `[독자가 실제로 치는 말] + [관점]`. 앞 15자 안에 키워드.
   - `description` 은 80~120자, `excerpt` 는 카드용 한두 문장.
   - `tags` 는 쉼표로 구분. 목록의 태그 필터와 '이어 읽기'가 이 값을 씁니다.

2. 표지 이미지를 `assets/img/cover-05.jpg` 로 넣고 경량화합니다.

   ```sh
   python3 tools/optimize_images.py assets/img/cover-05.jpg
   # 원본 1개 → cover-05.jpg(1280폭) · .webp · -720.jpg · -720.webp
   ```

3. 본문 문법

   | 표기 | 결과 |
   |---|---|
   | `## 소제목` | 목차에 자동으로 잡히는 소제목 (앵커 `sec-N`) |
   | `> 문장` | 인용구 |
   | `- 항목` | 목록 |
   | `![설명](assets/img/x.jpg)` | 본문 그림 (WebP가 있으면 먼저 보냄) |
   | `::: memo 제목` … `:::` | 저장용 체크리스트 상자 (글 하단 권장) |
   | `― NoOne` | 서명 |

4. 빌드합니다.

   ```sh
   python3 tools/build.py          # 생성
   python3 tools/build.py --check  # 임시 폴더에서만 생성해 확인
   ```

5. 커밋하고 `main` 에 푸시하면 GitHub Pages 가 몇 분 안에 반영합니다.

## 검색엔진·계측 설정

`site.config.json` 의 값을 채우면 다음 빌드부터 해당 태그가 들어갑니다.

| 키 | 쓰임 |
|---|---|
| `google_site_verification` | Google Search Console HTML 태그 인증 값(content만) |
| `naver_site_verification` | 네이버 서치어드바이저 메타 인증 값 |
| `goatcounter` | 예: `nowon` → `nowon.goatcounter.com` (쿠키 없는 방문 계측) |
| `utterances_repo` | `owner/repo` — utterances 앱을 저장소에 설치한 뒤에만 댓글이 열립니다 |

같은 이름의 환경변수(`GOOGLE_SITE_VERIFICATION` 등)로 넘길 수도 있습니다.
값이 비어 있으면 HTML에 `<!-- 소유확인 메타 슬롯 … -->` 주석만 남습니다.

## 미리 보기

```sh
python3 -m http.server 8000
# http://localhost:8000/
```

## 글과 이미지

이 저장소의 글과 이미지의 저작권은 글쓴이에게 있습니다. 무단 전재를 금합니다.
