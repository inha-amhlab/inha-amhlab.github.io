# 응용해양유체역학 연구실 홈페이지

GitHub Pages로 **무료** 운영되는 연구실 홈페이지입니다.
교수님 논문은 **매일 새벽 3시 OpenAlex에서 자동 수집**되어 논문 페이지와 각 연구 분야 페이지에 올라갑니다.

## 폴더 구조

```
data/                  ← 내용은 전부 여기서 수정
  site.yml               연구실 이름, 연락처, 논문 수집 설정
  professor.yml          교수님 소개
  members.yml            재학생 / 졸업생
  research.yml           연구 분야 + 자동 분류 키워드
  news.yml               수상 / 행사 / 학회
  publications_overrides.yml   논문 숨기기, 분류 수정, SCI/KCI 표기, 수동 추가
  publications.json      (자동 생성 — 직접 수정하지 마세요)
assets/                ← 디자인(style.css), 이미지(assets/img/...)
scripts/
  fetch_publications.py  논문 수집
  build.py               HTML 생성 → _site/
.github/workflows/deploy.yml   자동 수집·배포 설정
```

## 자주 하는 일

| 하고 싶은 일 | 방법 |
|---|---|
| 새 학생 추가 / 졸업 처리 | `data/members.yml` 수정 |
| 수상·행사 소식 추가 | `data/news.yml` 맨 위에 한 줄 추가 |
| 사진 넣기 | `assets/img/` 에 파일 업로드 → yml 의 `photo:` / `image:` 에 경로 입력 |
| 논문이 잘못된 분야에 붙음 | `publications_overrides.yml` 의 `topics:` 에 DOI와 분야 지정 |
| 엉뚱한 논문이 올라옴 | `publications_overrides.yml` 의 `hide:` 에 DOI 추가 |
| DB에 없는 논문 추가 | `publications_overrides.yml` 의 `manual:` 에 추가 |
| 분류 키워드 조정 | `data/research.yml` 의 `keywords:` 수정 |
| 지금 바로 논문 갱신 | GitHub → Actions → "Sync publications & deploy" → **Run workflow** |

GitHub 웹사이트에서 파일을 열고 연필(✏️) 아이콘으로 수정 → **Commit changes** 하면 1~2분 뒤 사이트에 반영됩니다. 컴퓨터에 아무것도 설치할 필요가 없습니다.

## 처음 한 번만: 배포 설정

1. GitHub에 연구실 계정(또는 Organization)을 만들고 이 폴더를 새 저장소로 올립니다.
2. 저장소 **Settings → Pages → Source** 를 **GitHub Actions** 로 선택합니다.
3. **Actions** 탭에서 워크플로를 한 번 실행하면 `https://<계정>.github.io/<저장소>/` 에 사이트가 열립니다.
4. 학교 도메인 연결:
   - 저장소 최상단에 `CNAME` 파일을 만들고 내용에 `hydro.inha.ac.kr` 한 줄을 적습니다.
   - 학교 전산팀에 **`hydro.inha.ac.kr` → `<계정>.github.io` CNAME 레코드** 설정을 요청합니다.
   - Settings → Pages 에서 Custom domain 확인 후 **Enforce HTTPS** 를 켭니다.
   - (전산팀 DNS 변경이 어렵다면, 지금처럼 학교 서버의 frame 페이지 주소만 GitHub Pages 주소로 바꿔도 됩니다.)

## 내 컴퓨터에서 미리보기 (선택)

```powershell
pip install pyyaml
python scripts/fetch_publications.py
python scripts/build.py
python -m http.server 8000 -d _site
```
브라우저에서 http://localhost:8000

## 논문 자동 수집 동작 방식

1. OpenAlex(무료 학술 DB)에서 교수님 저자 ID(`A5017970439`, ORCID `0000-0002-4384-0996`)의 모든 논문을 가져옵니다.
2. 같은 논문 중복(프리프린트 등)은 제목으로 합치고, 학술지 이름으로 SCIE/KCI 를 붙입니다.
3. 제목(3점)·초록/키워드(1점)에서 `research.yml` 키워드를 찾아 **3점 이상인 분야 최대 2개**에 자동 배치합니다.
4. 변경이 있으면 `publications.json` 을 커밋하고 사이트를 다시 배포합니다.

논문이 출판된 뒤 OpenAlex에 등록되기까지 보통 며칠~2주 정도 걸립니다.
수집 결과에 표기가 없는 학술지가 있으면 Actions 로그에 목록이 출력되니 `journal_index` 에 추가하세요.
