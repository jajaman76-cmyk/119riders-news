# 119라이더스 소식 홈페이지

배민플러스·쿠팡이츠플러스 라이더 소식 홈페이지예요.
`site/` 폴더가 실제로 인터넷에 올라가는 홈페이지예요.

## 폴더 구성

| 폴더·파일 | 하는 일 |
|---|---|
| `site/` | 완성된 홈페이지 (클라우드플레어가 이 폴더를 보여줘요) |
| `content/config.json` | 전화번호, 주소, 공지 문구, 영상, 필수템, 권역 목록 |
| `content/posts/` | 소식 글 (글 하나 = 파일 하나) |
| `static/` | 사진, 로고, 디자인(css), 움직임(js) |
| `build.py` | `content/`를 읽어서 `site/`를 새로 만드는 프로그램 |

## 처음 올리기 (클라우드플레어 페이지스)

1. 깃허브에서 새 저장소 만들기: 이름 `119riders-news`
2. 이 폴더의 파일을 전부 그 저장소에 올리기
3. 클라우드플레어 → Workers & Pages → 만들기 → Pages → 깃허브 연결
4. `119riders-news` 저장소 선택 후 설정
   - 프로젝트 이름: `119riders-news`
   - 프레임워크: 없음 (None)
   - 빌드 명령: 비워 두기
   - 빌드 출력 폴더: `site`
5. 저장하고 배포 → `https://119riders-news.pages.dev`

## 정식 오픈할 때

`content/config.json`에서 아래 두 가지를 바꾼 뒤 `python3 build.py`를 다시 실행해요.

- `"preview": true` → `false` (노란 "오픈 준비 중" 띠가 사라지고, 검색엔진에 노출돼요)
- 전화번호, 주소, 대표자명, 사업자번호 채우기

예시 글(`"sample": true`)은 검색엔진에 노출되지 않게 되어 있어요. 자동화가 실제 소식을 올리기 시작하면 지우면 돼요.

## 네이버·구글 검색 등록

1. 네이버 서치어드바이저 / 구글 서치콘솔에 사이트 주소 등록
2. 받은 확인 코드를 `config.json`의 `naver_site_verification`, `google_site_verification`에 넣기
3. 사이트맵 제출: `https://119riders-news.pages.dev/sitemap.xml`
