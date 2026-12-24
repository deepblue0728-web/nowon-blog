---
name: verify
description: Verify nowon-blog articles, build output, style rules, and privacy before committing or pushing.
---

# nowon-blog 검증 절차

변경 사항을 커밋하거나 PR/배포하기 전에 아래 순서를 끝까지 확인한다. 하나라도 어긋나면 수정 후 다시 검증한다.

## 1. 빌드 및 산출물 확인
```bash
python3 tools/build.py
```
- 오류 없이 종료되는지 확인한다.
- `index.html`, 해당 `posts/*.html`, `rss.xml`, `sitemap.xml`, `search.json`이 최신 상태로 갱신됐는지 확인한다.

## 2. 문체·금지어 점검 (`content/*.md`)
- `STYLE_GUIDE.md`와 `docs/DESIGN.md` 기준으로 직접 읽어 확인한다.
- 금지어(`결산표`, `점검표`, `장부`, `성과표`, `평가표`, `한 해 기록`, `이름이 불리고`, `당신`, `했으면 한다`, `했으면 좋겠다`, `고마웠다`, `뒤의 사람에게`)가 남아 있지 않은지 grep으로 확인한다.
- 본문 안 `**`, `<strong>`, `<em>`, 불필요한 `>` 인용구가 0건인지 확인한다.
- 글자 수·날짜·통계 같은 사실 주장이 있으면 직접 다시 계산해 틀림이 없는지 검증한다.

## 3. 개인정보·비밀값 점검 (`docs/SECURITY.md`)
- `git status`와 `git diff`에서 `drafts/`, 임시 파일, 개인 식별 정보(본명·연락처·주소·소속), 출품 원고, 토큰이 섞여 있지 않은지 확인한다.

## 4. 배포 후(푸시된 경우) 확인
- 홈·수정된 글 URL·`rss.xml`·`search.html` HTTP 200 응답 확인.
- 가능하면 데스크톱·모바일(390px) 스크린샷으로 가로 넘침 0px, 이미지 깨짐 0건 확인.

## 보고 형식
- 통과한 항목과 수치(빌드 여부, 금지어 건수, 개인정보 건수, HTTP 상태)를 짧고 사실대로 보고한다. 확인하지 못한 항목은 미확인으로 표시한다.
