# 치지직 공식 라운지 → 디스코드 알림

공개 게시판 5개(같이보기 안내 17, 이벤트 3, 업데이트 2, 공지사항 1, Muzzk 19)를 GitHub Actions에서 5분 간격으로 확인합니다. 네이버 로그인이나 디스코드 봇 계정이 필요하지 않습니다. Python 표준 라이브러리만 사용합니다.

## 기존 v1.0 사용자 업데이트

GitHub 저장소의 `notifier.py`만 이 버전으로 교체하고 커밋하세요. 기존 `state.json`은 절대 덮어쓰지 마세요. 워크플로 및 Secret은 그대로 사용할 수 있습니다. 원하면 README.md와 test_notifier.py도 교체하세요. 수동 실행 `test`로 5개 게시판의 최신 글을 확인하고, `run`으로 신규 게시판 2개를 초기화할 수 있습니다. 예약 실행이 먼저 초기화해도 괜찮습니다. 추가된 게시판의 기존 글은 정상 실행에서 전송하지 않으며 기존 3개 게시판의 알림 기록은 유지됩니다. 새 게시판의 첫 초기화 이전에 등록된 글도 기존 글로 처리됩니다.

## 설치 (GitHub 웹사이트만 사용)

1. 디스코드 PC 앱에서 알림을 받을 채널의 설정(톱니바퀴) → 연동(Integrations) → 웹후크(Webhooks) → 새 웹후크 → 웹후크 URL 복사. 채널 관리 권한이 필요합니다.
2. https://github.com/new 에서 `chzzk-notifier`라는 **Public** 저장소를 만드세요. Add a README file을 선택하면 기본 브랜치가 생성됩니다. 공개 저장소에는 코드와 공개 게시글 ID/초기화 시각만 올라갑니다.
3. ZIP 압축을 풉니다. 저장소의 Code → Add file → Upload files에서 `notifier.py`, `state.json`, `test_notifier.py`를 올리고 Commit changes를 누릅니다. README.md와 .gitignore는 선택입니다(기존 README를 덮어쓸 필요는 없습니다).
4. Code → Add file → Create new file에서 파일 이름을 **`.github/workflows/notify.yml`** 로 입력합니다. 압축 안의 동일한 경로의 파일 내용을 복사해 붙여넣고 Commit changes를 누릅니다. 숨김 폴더가 안 보이면 Windows 탐색기의 보기 → 표시 → 숨긴 항목을 활성화하거나, 별도로 제공된 notify.yml 파일을 사용하세요.
5. 저장소 Settings → Secrets and variables → Actions → New repository secret에서 Name을 `DISCORD_WEBHOOK_URL`로, Secret을 1단계에서 복사한 주소로 설정하고 Add secret을 클릭합니다. 주소를 소스 파일, README, 댓글에 넣지 마세요.
6. Settings → Actions → General의 Workflow permissions에서 쓰기 권한이 허용되는지 확인하세요. 워크플로에는 이미 `contents: write`가 들어 있습니다. 조직/브랜치 보호 규칙이 직접 푸시를 금지하면 해당 규칙에 맞게 설정해야 합니다.
7. Actions → CHZZK Discord Notifier → Run workflow → mode `test` → Run workflow. 5개 게시판에서 최신 글을 테스트 알림으로 보내며 상태는 변경하지 않습니다. 일부 또는 전부 실패하면 실행 로그를 확인하세요.
8. 테스트가 통과하면 같은 방식으로 mode `run`을 한 번 실행하세요. 처음 조회한 기존 게시글은 조용히 기록되고 이후 새 글만 전송됩니다. 자동 실행은 매시 02, 07, 12, …, 57분으로 설정됩니다. 이미 예약 실행이 초기화를 끝냈다면 이 단계에서 중복 초기화하지 않습니다.

## 실행 모드

- `test`: 실제 게시글 링크가 포함된 테스트 알림을 게시판당 1개 전송. 상태는 변경하지 않음.
- `run`: 새 게시글만 전송. 최초 실행 시 기존 글은 전송하지 않음.
- `check`: 디스코드 전송 없이 게시판 읽기만 테스트. 웹후크 불필요.

로컬에서 `python notifier.py --mode check` 또는 `python -m unittest -v`를 실행할 수도 있습니다. 로컬에서 실제 전송하려면 환경변수 DISCORD_WEBHOOK_URL이 필요합니다. GitHub에 설정한 Secret은 로컬에 자동 전달되지 않습니다.

## 운영 주의 사항

- 표준 GitHub-hosted runner를 사용하는 공개 저장소는 무료입니다. 비공개 저장소는 무료 분량 제한이 있어 5분 설정을 그대로 쓰면 초과할 수 있습니다. 예약 실행은 지연/누락될 수 있고 공개 저장소가 60일간 활동이 없으면 자동 비활성화될 수 있습니다. Actions에서 다시 활성화하세요.
- 네이버 게임 웹에서 사용하는 비공식 내부 API를 이용합니다. 공식 지원 계약은 없고 응답 구조나 해외 IP 접근 정책이 바뀔 수 있습니다. 자동 수집이 네이버 약관 및 정책에 부합하는지 확인하세요. HTTP 403/429 시 해당 회차는 중단하며, 계속 발생하면 Actions에서 워크플로를 비활성화하세요. 차단을 우회하지 않습니다.
- 이 환경은 외부 API 요청을 완료할 수 없었습니다. 테스트 7개는 모의 데이터로 통과했지만 실서비스 전송은 미검증입니다. 반드시 수동 test로 실제 응답과 웹후크를 확인하세요.
- 글 수정/댓글은 전송하지 않습니다. 30개 최신 글을 중심으로 필요한 경우 최대 5페이지를 확인합니다. 장기 장애나 상단 고정글, 급격히 많은 글이 등록되는 경우 일부 누락될 수 있습니다. 전송 직후 GitHub에 상태 저장이 실패하면 다음 실행에 중복 전송될 수 있습니다.
- `state.json`을 삭제하거나 초기화하면 이전 상태를 잃습니다. 로그의 Save notification state 단계가 정상인지 확인하세요. Webhook 주소가 노출되면 디스코드에서 삭제 후 다시 생성하고 Secret을 갱신하세요.

## 참고
- API 구조 참고: https://github.com/DaeDosi/discord-bot (싱드컵 이벤트 수집)
- GitHub 예약 실행: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- GitHub 사용량: https://docs.github.com/en/actions/concepts/billing-and-usage
