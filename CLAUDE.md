# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 이 프로젝트 디렉토리

`madup0514` — 마케팅 자동화·데이터 수집 작업용 워크스페이스.
현재 산출물: `coupang_소고기_top3.csv` (쿠팡 소고기 검색결과 상위 3개 스크래핑)

---

## 설치된 도구 및 환경 (2026-05-14 기준)

### Claude Code 글로벌 설정 (`~/.claude/`)

마케터·디자이너 환경팩이 적용되어 있음 (`claude-config-pack-marketer-mac`).

**활성 훅:**
- `SessionStart` — git 상태 + 활성 작업 자동 요약
- `UserPromptSubmit` — `skill-activator.sh` 로 작업 유형별 스킬 자동 감지
- `PostToolUse` (Write/Edit) — `track-edits.sh` 로 편집 로그 기록
- `PreCompact` — `backup-transcript.sh` 로 대화 자동 백업

### MCP 서버

| 서버 | 명령어 | 용도 |
|------|--------|------|
| `playwright` | `npx @playwright/mcp@latest` | 브라우저 자동화 (user-scope 전역) |

### browser-harness

```bash
browser-harness <<'PY'
# CDP로 실제 Chrome 직접 제어
print(page_info())
PY
```

- 설치 경로: `~/Developer/browser-harness`
- 실행 파일: `~/.local/bin/browser-harness` (uv tool install -e .)
- SKILL.md: `~/Developer/browser-harness/SKILL.md` (`~/.claude/CLAUDE.md`에 `@` import 등록됨)
- Chrome 연결: `chrome://inspect/#remote-debugging` 체크박스 활성화 필요 (1회)

### 스킬 목록 (`~/.claude/skills/` + `~/.agents/skills/`)

**마케터 환경팩 스킬:**
- `taste-skill` — 시니어 UI/UX 디자인 감각
- `soft-skill` — 고급 에이전시 스타일 디자인
- `redesign-skill` — 기존 사이트 프리미엄 리디자인
- `frontend-slides` — HTML 프레젠테이션 생성
- `output-skill` — 긴 출력 강제 (코드 잘림 방지)
- `remotion-best-practices` — React 영상 제작

**insane-search:**
- WAF·CAPTCHA·로그인벽 자동 우회 (Phase 0→3 에스컬레이션)
- 쿠팡, 네이버, 트위터/X, 레딧, 링크드인 등 막힌 사이트 자동 처리

**Vercel 스킬팩 (`vercel-labs/agent-skills`):**
- `deploy-to-vercel`, `vercel-react-best-practices`, `vercel-composition-patterns`
- `web-design-guidelines`, `vercel-react-view-transitions`
- `vercel-cli-with-tokens`, `vercel-react-native-skills`

### 슬래시 커맨드 (`~/.claude/commands/`)

| 커맨드 | 용도 |
|--------|------|
| `/brainstorm` | 아이디어 발산 |
| `/plan` | 큰 작업 계획 수립 |
| `/project-docs` | 프로젝트 문서 생성 |
| `/project-docs-update` | 프로젝트 문서 갱신 |
| `/extract-to-drive` | 상품 이미지 → Google Drive → 시트 |
| `/checkpoint` | 진행 상황 저장 |
| `/learn` | 잘된 패턴 메모리 저장 |
| `/sessions` | 세션 관리 |
| `/find-skills [검색어]` | skills CLI 검색 (`vercel-labs/skills` 래퍼) |

### skills CLI

```bash
skills find "검색어"          # 스킬 검색
skills list -g               # 설치된 글로벌 스킬 목록
skills add owner/repo -g -y  # 스킬 설치
```

---

## 데이터 수집 패턴

이 워크스페이스에서 검증된 스크래핑 패턴:

**Playwright MCP로 쿠팡 스크래핑:**
```
ProductList_productList__* 컨테이너 → li 아이템 → [class*="ProductName"], [class*="Price"] 셀렉터
```

**browser-harness로 실제 Chrome 제어:**
```python
browser-harness <<'PY'
new_tab("https://www.coupang.com")
wait_for_load()
print(page_info())
PY
```

결과물은 현재 프로젝트 디렉토리(`/Users/moonseokmin/coding/madup0514/`)에 CSV로 저장.
