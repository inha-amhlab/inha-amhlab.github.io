# AMHL 연구실 홈페이지 — AI 유지보수 안내서

인하대 응용해양유체역학 연구실(구원철 교수) 홈페이지. GitHub Pages로 배포되는 정적 사이트다.
연구실 구성원은 직접 파일을 고치지 않고 AI에게 요청해 관리한다. 요청은 대부분 한국어로 온다.

## 구조

- `data/*.yml` — 사이트 내용 전부. **수정은 거의 항상 여기서 끝난다.**
  - `site.yml` 연구실 정보·연락처·OpenAlex/ORCID ID
  - `professor.yml` 교수 소개 / `members.yml` 재학생(current)·졸업생(alumni) → 각각 professor.html · members.html · alumni.html 세 페이지로 완전히 나뉜다 (상단 메뉴 Members ▾ 를 마우스로 올리거나 클릭하면 Professor · Members · Alumni 하위 메뉴가 열린다. Members 자체는 페이지 링크가 아니라 버튼이다. 세 페이지에 서로의 내용을 섞어 넣지 않는다). 옛 링크 members.html#professor·#alumni 는 자동으로 새 페이지로 넘어간다.
  - `research.yml` 연구 분야(순서 = 표시 순서) + 자동 분류 `keywords`, `icon`. 상단 메뉴 Research 는 누르면 research.html(카드 목록)로 가고, 옆 ▾ / 마우스 올리기로 분야 목록이 열려 research/slug.html 상세 페이지로 바로 이동한다 (분야를 추가하면 메뉴에도 자동으로 생긴다).
  - `news.yml` 수상(awards)·행사(events)·학회(conferences) → 각각 awards.html · events.html · conferences.html 세 페이지로 나뉜다 (상단 메뉴 News ▾ 하위 메뉴 Awards · Conferences & Seminars · Events. 학회 페이지 제목은 "학회 및 세미나 발표"이며 초청강연·세미나도 여기에 넣는다). 옛 주소 news.html(#…) 은 자동으로 새 페이지로 넘어간다.
  - `publications_overrides.yml` 논문 숨기기(hide), 분야 강제 지정(topics), SCIE/KCI 표기(journal_index), 수동 추가(manual)
- **영문판 `/en/`**: 같은 yml 로 `_site/en/` 에 영문 페이지가 함께 만들어진다 (상단바 오른쪽 KO/EN 전환은 같은 페이지의 다른 언어판으로 간다). 화면 고정 문구는 build.py 의 `tx("한국어", "English")`, yml 내용은 `data/en.yml` 번역표(`"한국어 원문": "English"`)로 바뀐다. 번역이 없으면 영문 페이지에 한국어가 그대로 나오고, 빌드 출력에 `[en] 번역 없음` 목록이 뜬다. **yml 에 한국어 문구를 추가·수정하면 en.yml 에도 영문을 추가**한다(원문이 바뀌면 왼쪽 키도 같이 고친다). 사람 이름은 members.yml `name_en` 을 쓴다. 영문 이름·논문 영문 제목은 확인된 것만 적는다.
- `data/publications.json` — **자동 생성물. 직접 수정 금지.** 고칠 일은 overrides로 처리한다.
- `scripts/fetch_publications.py` OpenAlex 수집·중복 제거·분류 → publications.json
- `scripts/build.py` yml + json → `_site/` HTML (외부 템플릿 엔진 없음, f-string)
- `scripts/icons.py` 연구 분야 선 그림 SVG
- 링크 미리보기(카카오톡 등) 대표 이미지: `assets/og-image.jpg` (1200×630, 메인 상단과 같은 그림). 모든 페이지 head 의 og 태그가 이 그림을 쓴다.
- 로고: `assets/logo-mark.svg`(헤더용), `assets/logo.svg`(반사 효과 포함), `assets/favicon.svg`. 기존 Wix 로고(`assets/img/lab/amhl-logo.jpg`)를 Times New Roman Bold 윤곽선으로 다시 그린 벡터라 확대해도 선명하다. 로고를 바꿀 때도 래스터 확대가 아니라 SVG 로 만든다.
- `assets/` style.css, main.js(모바일 메뉴·논문 필터), favicon.svg, `img/`(사진)
- 메인 첫 화면 인트로: build.py `INTRO_HEAD`·`intro_html`, style.css `v11`. 브라우저 탭마다 처음 한 번만(sessionStorage) 약 3초, 클릭·키로 건너뜀. 시간 흐름은 CSS 에만 있어 JS 가 실패해도 저절로 사라진다. 끄려면 page() 의 `INTRO_HEAD`/`intro_html` 두 줄을 지운다.
- 404 페이지: build.py `build_404()` → `_site/404.html`. 어느 주소에서든 열리므로 링크를 루트 기준(`/…`)으로 쓴다 (사이트가 계정.github.io 루트와 학교 도메인 루트에 있기 때문). GitHub Pages·Cloudflare Pages 모두 이 파일을 쓴다.
- `.github/workflows/deploy.yml` 매일 03:00 KST + push 시: 수집 → 변경 시 커밋 → 빌드 → Pages 배포

## 작업 방법

1. 요청에 맞는 `data/*.yml` 을 고친다.
2. 확인: `python scripts/build.py` 가 에러 없이 끝나야 한다. (필요하면 `python -m http.server 8000 -d _site` 로 미리보기)
3. 커밋 메시지는 한국어로 무엇을 바꿨는지 쓴다. 예: `구성원: 김OO 석사과정 추가`
4. push 하면 1~2분 뒤 자동 배포된다.

논문 분류 규칙을 바꿨다면 `python scripts/fetch_publications.py` 를 실행해 분야별 편수가 이상하지 않은지 확인하고 publications.json 도 함께 커밋한다.

## 자주 오는 요청

- **신입생 추가**: `members.yml` current 해당 group에 추가. `name_en` 과 논문 저자 표기가 다르면 `aliases` 에 넣는다(논문 목록에서 굵게 표시하는 데 쓰임).
- **구성원 카드·졸업생 표의 '논문 N편'**: publications.json 에서 저자 표기가 `name_en`·`aliases` 와 같은 논문을 자동으로 모은다. 빠진 논문이 있으면 그 논문의 저자 표기를 `aliases` 에 추가하고, 동명이인 논문이 섞이면 `not_my_papers: [DOI]` 로 뺀다.
- **졸업 처리**: current 에서 항목을 지우고 alumni 해당 group 맨 위에 `graduated: "YYYY.MM"`, `thesis:` 와 함께 추가. 졸업생 이메일은 옮기지 않는다.
- **수상·행사·학회 소식**: `news.yml` 해당 목록 맨 위에 추가. 메인 화면은 최근 논문 5편과 소식 최신 8개를 나란히 보여 준다. 두 칸 높이가 많이 어긋나면 build.py `N_FEED` 를 조정한다. 학회·세미나는 `date:` 를 적어야 메인에도 나오고, 초청강연·세미나는 `tag: Seminar` 를 붙인다. 학회 사진이 여러 장이면 `gallery:` 목록을 붙인다(카드를 누르면 ‹ › 로 넘겨 봄, 5~10장 권장). 쉼표가 들어간 값은 반드시 큰따옴표로 감싼다 (flow mapping `{ }` 안에서 쉼표가 값을 끊는다).
- **논문이 잘못된 분야에 있음**: overrides `topics:` 에 `DOI: [slug, ...]`.
- **엉뚱한 논문**: overrides `hide:` 에 DOI.
- **새 학술지가 SCIE/KCI 표기 없음**: 수집 스크립트 출력에 목록이 나온다. 등재 여부를 확인할 수 없으면 추측하지 말고 사용자에게 묻는다.
- **연구 분야 설명**: `research.yml` 의 summary·points 는 실제 발표 논문 제목·초록을 근거로 쓴다. 논문에 없는 연구(예: 파력발전 PTO 제어)는 넣지 않는다. 상세 페이지 '대표 논문'(최근 학술지 3편)은 publications.json 에서 자동으로 채워진다.
- **연구 분야 그림을 논문에서 가져올 때**: 연구실이 쓴 논문의 그림은 학술지와 관계없이 써도 된다 (연구실 결정, 2026-12). 다른 연구의 그림을 인용해 실은 그림은 쓰지 않는다. 구독형 논문은 사용자의 Zotero 폴더 `OneDrive/3. RESOURCE/zotero/zotero_md/<논문 제목>/` 에 그림이 jpeg 로 추출돼 있다. 대표 그림(`image`)은 최신 여부보다 그 분야를 가장 잘 보여 주는 그림으로 고른다 (사용자 결정, 2026-12). gallery 항목에 `source: DOI`, `license: CC BY` 를 적으면 '출처: 저자 외 (연도), 학술지 · 라이선스' 가 자동으로 붙는다. 대표 그림은 `image_source`·`image_license`.
- **새 연구 분야**: `research.yml` 에 항목 추가(slug는 영문 소문자-하이픈). icon 은 icons.py 에 있는 이름 중 고르거나 새로 그린다.

## 지켜야 할 규칙

- **이 저장소는 공개다.** 비밀번호, API 키, 내부 문서, 공개 전 연구 결과, 본인이 공개에 동의하지 않은 개인정보(개인 전화번호 등)를 커밋하지 않는다. 한 번 커밋하면 기록에 남는다.
- **사진은 줄여서 올린다**: 긴 변 1600px 이하, JPEG 품질 80 전후, 장당 500KB 이하. 경로는 `assets/img/members/`, `assets/img/news/`, `assets/img/research/`. 고화질 원본은 연구실 NAS에 보관한다.
- 사진 연결: 구성원 `photo:`, 연구 분야 `image:`(대표)·`gallery:`(`{ src, caption }` 목록), 소식 `image:`. 파일 이름은 영문 소문자-하이픈. 프로필 사진은 흰 여백을 잘라서 넣는다(원형으로 잘림).
- 1MB 넘는 GIF 는 mp4 로 변환하고 같은 이름의 .jpg 포스터를 함께 둔다 (`ffmpeg -i in.gif -movflags +faststart -pix_fmt yuv420p -vf "scale=trunc(iw/2)*2:trunc(ih/2)*2" -c:v libx264 -crf 26 out.mp4`).
- 기존 Wix 사이트(wckoo7.wixsite.com/-site-1)에서 2026-12 에 사진을 모두 옮겨 왔다. 사진이 없는 항목: 졸업생 류승걸, 2019 추계·2020 학회, 해양구조물/양식장 분야 대표 그림.
- 링크는 상대 경로를 유지한다 (`research/` 하위 페이지는 `rel="../"`). 사이트가 `계정.github.io/저장소/` 와 학교 도메인 양쪽에서 동작해야 한다.
- 디자인을 바꿀 때는 모바일(폭 375px)에서도 확인한다.
- Python 의존성은 `pyyaml` 하나뿐이다. 새 패키지를 늘리지 않는다.

## 도메인

학교 도메인 `hydro.inha.ac.kr` 은 학교 서버의 frameset 페이지가 이 사이트(https://inha-amhlab.github.io/)를 frame 으로 감싸서 보여 준다.
학교 보안 정책상 외부에 구축한 홈페이지는 DNS 직접 등록(CNAME)을 해 주지 않는다 (정보통신처 IT인프라팀 답변, 2026-12). 간접 등록 방식은 frameset(현재, 주소창에 학교 주소 유지)과 리다이렉트(주소창에 github.io 노출) 두 가지이고, 연구실은 frameset 을 쓰기로 했다.
- **저장소 Settings → Pages → Custom domain 은 비워 둔다. `CNAME` 파일도 만들지 않는다.** 넣으면 github.io 가 hydro.inha.ac.kr 로 넘기고, 학교 frame 이 다시 github.io 를 불러와 접속이 무한 반복된다.
- `site.yml` 의 `share_url` 은 github.io 주소로 둔다. (hydro.inha.ac.kr 링크를 공유하면 미리보기는 학교 frameset 페이지의 정보로 나온다.)
- 학교 frameset 페이지에는 viewport 설정이 없어 휴대폰에서 frame 폭이 약 980px 이 된다. 이를 보정하는 스크립트가 build.py `FRAME_FIX` 에 있다 (frame 안 + 휴대폰일 때만 동작). style.css 에 폭 조건(`@media (max-width:…px)`)이나 vw·vh 를 새로 써도 자동으로 따라가지만, JS 에서 화면 폭을 볼 때는 `window.amhlWidth || window.innerWidth` 를 쓴다.
- frame 안 휴대폰 화면 확인: viewport 설정이 없는 `<frameset rows="100%,*"><frame src="index.html"><frame src="about:blank"></frameset>` 페이지를 _site 에 임시로 만들어 모바일(375px) 화면으로 연다.
