# 매니저 4인 캐릭터 리깅 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 매니저 4명을 먹선·한지 화풍의 파츠 그림으로 바꾸고, 실제 에이전트 이벤트에 맞춰 화면에서 가볍게(CSS 루프) 움직이게 한다.

**Architecture:** 블렌더는 빌드 타임에만 파츠 WebP 와 rig JSON 을 만든다. 앱에서는 순수 리듀서 `reduce(world, input)` 가 4명의 몸 상태와 카펫 대기열을 정하고, `RiggedCharacter` 가 SSR 로 `<img>` 스택을 그린 뒤 `data-state` 에 걸린 CSS `@keyframes` 로만 상시 동작을 낸다. framer-motion 은 카펫 이동(1회성)에만 쓴다.

**Tech Stack:** Next.js 16.2.1 · React 19.2.4 · framer-motion 12.38 · zustand 5 · vitest 2 (node 환경) · Blender 5.3.1 헤드리스 · Python 3 + Pillow 10.2 + numpy · pytest · bash + jq · Chrome DevTools Protocol(의존성 없이 Node 내장 WebSocket)

**Spec:** `docs/superpowers/specs/2026-12-13-manager-character-rig-design.md` (v2, 사용자 승인 2026-12-13). 이 계획의 `§` 표기는 모두 그 문서의 절이다.

## Global Constraints

- 새 **런타임** 의존성 0개(§3). 개발 도구도 새로 설치하지 않는다: Pillow·numpy·pytest·jq·google-chrome·blender 는 이미 있다.
- Node 명령은 비대화형 셸에서 `source ~/.nvm/nvm.sh` 뒤에 실행한다(`npx` 가 PATH 에 없다).
- 블렌더는 항상 `setarch -R blender -b --factory-startup --python-exit-code 1 -P <script> -- <args>` 로 실행한다(아래에서 `$BL` 로 줄여 쓴다). `setarch -R`(ASLR 끔)이 없으면 Freestyle 파츠 렌더의 픽셀이 프로세스마다 달라진다 **[검증 단계 실측]**. 실행 중인 블렌더·Blender MCP 는 쓰지 않는다.
- **블렌더 내장 파이썬(3.13)에는 Pillow 가 없다.** 블렌더 스크립트는 렌더 PNG 와 메타 JSON(피벗·파츠 목록)만 쓴다. 합성·WebP·후광·rig JSON·`index.ts` 는 시스템 `python3` 후처리가 맡는다. 블렌더 스크립트는 첫머리에서 `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` 로 형제 모듈을 불러온다(`-P` 는 스크립트 폴더를 path 에 넣지 않는다).
- 머티리얼 Emission 색과 Freestyle 선 색은 scene-linear 다. hex 는 반드시 `rigkit.hex_to_linear` 로 바꿔 넣는다(그대로 넣으면 출력이 밝아진다).
- 얼굴 선은 **잉크 Emission 커브로 고정**한다(Grease Pencil 안 씀). 얼굴 커브는 컬렉션 `face_ink` 에 두고 Freestyle 라인셋에서 제외한다(안 빼면 커브 둘레에 외곽선이 붙어 약 6px 가 된다).
- 먹선 `#1d1611`. 외곽선 **2.0%·H**, 안쪽 선 **1.2%·H**(농도 80%), 얼굴 선 **1.6%·H**. H = 렌더 캔버스 안 캐릭터 bbox 높이(px). Calligraphy 미사용(쓰면 max/min ≤ 1.3).
- 관복 바탕색: 정도전 `#2C5F8D`, 장영실 `#B8651E`, 정약용 `#7BA05B`(`characters.ts` 의 hex, 먹선 대비 2.66·4.19·5.98). 이순신 갑주 `#5F80A8`(관문 2 결정, 대비 4.37).
- 팔레트: 한지 `#efe4c8`, 피부 `#f6d9b4`, 사모 `#221a14`, 금 `#d8b13a`/`#b98a2e`, 깃 `#f4ecd8`, 볼터치 `#e88f7e`(이순신 0 또는 ≤30%), 朱 `#b5302a`. 뷰 변환 Standard. 머티리얼은 Emission 단색만.
- `scene.render.dither_intensity = 0`, `render.use_stamp*` 전부 False, `film_transparent = True`.
- 품위 상한(§5.6): 머리 ±4°, 몸 ±6°, squash ≤2%, 끄덕임 1회, tween(easeInOut)만, 국궁 20~25°·공수·내려가기 ≥0.6s·멈춤 ≥0.3s, 뒷걸음 복귀. 금지: 손바닥 내밀기, 고개 젓기, 과장된 표정, 칼을 뽑거나 만지는 동작. 이순신 칼은 어떤 파츠 그룹 애니메이션에도 속하지 않는다.
- 복식(§5.1): 정도전·장영실은 흉배 없음. 정도전 소품 두루마리, 장영실 앙부일구, 이순신 두정갑+투구+칼집에 꽂힌 칼(+반려용 두루마리·朱 도장), 정약용 학 흉배+서책·붓.
- 매니저 방향은 화면 중앙을 향하는 한 방향만 렌더한다. `scaleX(-1)` 금지. `planner-dojeon`·`ideator-yagyong` = `facing:"right"`, `implementer-yeongsil`·`reviewer-sunsin` = `facing:"left"`.
- 박물관·교과서 그림, 광화문 동상, 표준영정의 포즈·얼굴을 따라 하지 않는다.
- 커밋은 작업 단위마다 해도 된다. **푸시는 매번 사용자에게 다시 묻는다.** 커밋 메시지 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- `~/.claude/settings.json` 수정(훅 등록)은 **Task 11 에서 사용자 승인 뒤에만**.
- 저장소 안의 앱이 복사한 사본(`vibe_coding_practive/`, `dogam-samples/`, `setup-ubuntu.sh`)은 커밋하지 않는다. vitest·tsc·eslint 는 Task 1 에서 이 폴더들을 검사 범위에서 뺀다(지금은 tsc 오류 496건·eslint 95건이 전부 이 폴더에서 나온다).
- **[관문 뒤 확정, 2026-12-14]** 배경 = (a) 한지 톤(후광 없음, `--halo` 안 씀). 렌더 엔진 = **Cycles**(BOX 필터 폭 1.0) + 메타데이터 없는 PNG 직접 쓰기(EEVEE 는 스파이크에서 색·선 검사 불합격, Cycles PNG 메타데이터에 렌더 시간이 들어가 해시가 달라짐). 얼굴 role(`eyes-*`·`mouth*`) 파츠는 그룹 `head`. 국궁 시트는 정확히 12프레임(`validate_rig` 가 검사). 관문 2 보강: 몸·사모의 3/4 방향감, 학 흉배 식별, 앙부일구 모양. 파츠 ±8° 구멍 검사는 실패할 수 있는 정의(회전 후 내부 구멍 = α<128 이면서 4방향 이웃이 α≥128)로 바꾼다.
- JSON 을 import 해 타입에 넣을 때는 `as Scenario[]`, `as RigData` 로 단언한다(JSON 의 문자열은 리터럴 유니온으로 추론되지 않는다). 테스트 헬퍼도 strict 타입 검사 대상이다(tsconfig include 가 `**/*.ts(x)`).

## 이 계획이 정한 값 (스펙이 빌더에게 맡긴 것)

| 항목 | 값 | 근거 |
|---|---|---|
| 표시 박스 | 매니저 **128×128 CSS px** (`DISPLAY_BOX`) | §6 범위 96~128. 폴백 SVG 도 같은 박스 |
| 렌더 캔버스 | **256×256 px**, 캐릭터 H ≈ 205px(캔버스의 80%) | 2배 해상도 + 국궁 여백. 외곽선 ≈ 4.1px = 표시 2px |
| 시간 상수 | `SUMMON_MS 400` · `CARPET_IN_MS 500` · `BOW_DOWN_MS 600` · `BOW_HOLD_MS 400` · `BOW_UP_MS 400` · `CARPET_OUT_MS 500` · `REPORT_MS 2400`(앞 5개 합) · `DONE_MS 600` · `REJECT_MS 1600` · `STALE_BOW_MS 10000` · `ACTIVE_SAFETY_CAP_MS 1800000` | §5.3 표의 값. reject 는 두루마리 등장 0.4 + 도장 0.4 + 유지 0.8 |
| 깜빡임 | 주기 정도전 4.3s · 장영실 5.1s · 이순신 3.7s · 정약용 5.9s, 감긴 구간 = 주기의 2.5%(93~148ms) | CSS 키프레임은 퍼센트라 120ms 를 정확히 못 맞춘다 |
| 숨쉬기 | idle 3.5s · working 2.8s, translateY 표시 1.25px | §5.3 |
| 국궁 시트 | 포즈 13개(t=0..12/12). **포즈 0 은 대기 파츠 그대로이고 시트에는 포즈 1~12 의 12프레임만** 넣는다 | 시트는 손실 WebP 라 포즈 0 을 시트에 넣으면 전환 순간 압축 차이가 튄다. 포즈 0 합성본 == 대기 합성본은 무손실로 빌드 때 검사 |
| 카펫 위치 | 서는 곳 = **카펫 중앙선**(x = 0.5×W), 발끝 y = `0.45×H + 1.1×box.h` (임금 발끝 아래) | 국궁은 한 번에 1명이라 중앙에 서도 된다. 중앙선 ± 오프셋이면 1280px 에서 뒷줄 매니저와 겹친다. Task 10 테스트로 고정 |
| 겹침 순서 | 뒷줄(top 70%) z10, 앞줄(top 88%) z12, 국궁 중 z25, 임금 z20 그대로 | §5.4 |
| `task_end` | `report`·`summoned` 가 아닌 매니저 전원 `done` | 훅이 아직 안 보내므로 지금은 mock 버튼만 발동 |
| `agent_dispatch`·`agent_message` | 리듀서는 무시 | 훅이 보내지 않는다. 말하기 상태는 비목표 |
| `animate` 플래그 | **1회성 전이(summoned·report·done·reject)만** 끈다. idle·working 의 숨쉬기·깜빡임은 항상 돈다. 기본값 `!hidden` | 숨은 탭에서는 브라우저가 CSS 애니메이션을 어차피 멈춘다 |
| 국궁 다시 재생 | 같은 매니저가 report→report 로 이어져도 `since` 가 바뀐다. 화면은 report 일 때 `key={since}` 로 다시 마운트해 CSS·framer 를 처음부터 재생 | `data-state` 값이 같으면 CSS 타임라인이 다시 시작되지 않는다 |
| 국궁 최저점 말풍선 | report 중에는 말풍선을 멈춤 구간(시작 +1100~1500ms)에만 보인다(같은 2.4s CSS 타임라인의 visibility 키프레임). report 가 아니면 지금처럼 | §5.3 표, §5.7 발화 |
| 블렌더 모듈 이름 | `MODULES = {"planner-dojeon":"dojeon", "implementer-yeongsil":"yeongsil", "reviewer-sunsin":"sunsin", "ideator-yagyong":"yagyong"}` (`characters/<module>.py`) | 하이픈은 모듈 이름이 될 수 없다 |
| 이름 라벨·도제 패딩 | 이름 라벨을 박스 아래 `position:absolute; top:100%` 로 빼고 도제 `paddingBottom` 을 없앤다. **매니저 래퍼 높이 = 박스 128px** | 래퍼가 `translate(-50%,-100%)` 로 열 전체 바닥을 앵커에 붙이므로, 라벨이 안에 있으면 실제 박스가 라벨 높이만큼 위로 뜬다 |
| `.blend` | `art/blender/scripts/build_managers.py` 가 절차적으로 만들어 `art/blender/managers.blend` 로 저장. **스크립트가 원본**, `.blend` 는 확인용 산출물로 커밋 | 결정적 재생성(§5.2) |

## Review Focus

1. **숨은 탭에서 쌓인 종료가 돌아올 때 한꺼번에 재생됨** — 탭을 숨긴 사이 4명이 끝나면, 돌아왔을 때 국궁 4번이 연달아 나오지 말고 최종 상태(idle)로 바로 보여야 한다. → Task 7 `visibility` 테스트.
2. **처음 보는 에이전트 이름·`agent_id` 없는 입력** — `my-custom-agent`, `unknown`, `agentId` 가 빠진 구버전 이벤트가 와도 오류 없이 무시하거나 카운터로 세야 한다. → Task 4(훅), Task 6(리듀서) 테스트.
3. **start 직후 0.1초 안에 end** — 불림 연출(0.4s) 도중 끝나도 국궁이 정확히 1번, 겹치지 않게 나와야 한다. → Task 7 테스트.
4. **같은 이벤트가 두 번 도착**(재연결·재생 스크립트 중복) — id 로 걸러 카운트가 2가 되면 안 된다. → Task 6 테스트.
5. **좁은 화면(1280×800, 1366×768)에서 카펫 위 국궁 위치가 임금·다른 매니저와 겹침** — 섹션 크기에 비례한 위치가 임금 박스와도, 제자리에 서 있는 다른 3명의 박스와도 겹치지 않아야 한다. → Task 10 `carpetTarget` 테스트.

---

## 진행 순서와 사용자 관문

```
Phase 0  Task 1 → Task 2(스파이크) → [관문 1: 화풍·배경 선택, 합격/대안 전환]
         Task 3(4인 2D 시트)        → [관문 2: 얼굴·복식·이순신 색 승인]
Track A  Task 4~10 (관문 1 직후 시작 가능, 기존 SVG 폴백으로 동작) → Task 11 [관문 3: 훅 등록 승인]
Track B  Task 12~18 (관문 1·2 통과 뒤)
Track C  Task 19~20
```

**스파이크가 실패하면**(관문 1 에서 대안 선택): Track B(Task 12~18)는 쓰지 않는다. 같은 `RigData` 형식을 내는 "코드 SVG 파츠" 계획을 새로 써서 대체한다. Track A 와 Task 19~20 은 그대로다.

---

## Phase 0 — 검증과 관문

### Task 1: 테스트 범위 고정 + 유휴 성능 측정 도구

**Files:**
- Modify: `vitest.config.ts`, `tsconfig.json`, `eslint.config.mjs`
- Create: `scripts/perf-idle.mjs`
- Create: `scripts/perf-baseline.json` (측정 결과)

**Interfaces:**
- Produces: `node scripts/perf-idle.mjs <url> [--seconds 5] [--runs 3] [--settle 2]` → stdout 에 JSON 한 줄 `{"url":..., "runs":[...], "median":{"taskMs":number,"paints":number,"rafs":number,"layouts":number}}`. Task 2·19 가 쓴다.

- [x] **Step 1: vitest include 를 저장소 코드로 한정**

`vitest.config.ts` 의 `test` 에 `include: ["src/**/*.test.{ts,tsx}", "hooks/**/*.test.ts", "scripts/**/*.test.{ts,mjs}"]` 추가.

- [x] **Step 2: tsc·eslint 범위도 한정** — `tsconfig.json` `exclude` 에 `"vibe_coding_practive"`, `"dogam-samples"`, `"art"` 추가. `eslint.config.mjs` 의 `globalIgnores` 배열에 `"vibe_coding_practive/**"`, `"dogam-samples/**"`, `"art/**"` 추가.

- [x] **Step 3: 확인** — Run: `source ~/.nvm/nvm.sh && npx vitest run && npx tsc --noEmit && npm run lint` / Expected: `Test Files 3 passed`, tsc 오류 0, eslint errors 0 (지금은 vitest 5 failed, tsc 496, eslint 95).

- [x] **Step 4: `scripts/perf-idle.mjs` 작성**

의존성 없이: `google-chrome --headless=new --remote-debugging-port=<빈 포트> --user-data-dir=<mkdtemp> --window-size=1280,800` 실행 → `/json/version` 의 브라우저 ws 로 `Target.createTarget` → 페이지 세션에서 `Tracing.start`(categories `devtools.timeline,disabled-by-default-devtools.timeline`) 는 `--settle` 초 뒤에 시작해 `--seconds` 초 기록. 렌더러 메인 스레드(`thread_name` 이 `CrRendererMain`)에서 집계:
  - `taskMs` = 최상위 `RunTask` 의 `dur` 합(µs→ms)
  - `paints` = `Paint` 수, `rafs` = `FireAnimationFrame` 수, `layouts` = `Layout` 수
  - `--runs` 회 반복 후 각 지표 중앙값. 끝나면 크롬 프로세스와 임시 프로필을 지운다.

- [x] **Step 5: 기준선 측정** — `npm run build && npm run start` 를 백그라운드로 띄우고(최종 측정 Task 19 와 같은 조건) Run: `node scripts/perf-idle.mjs http://localhost:3000 --runs 3 > scripts/perf-baseline.json` / Expected: `median.taskMs` > 0, `rafs` > 0 (지금 아바타 y 흔들림이 framer rAF 를 쓴다, 5초에 약 300). 절대값은 스펙의 56~60ms 와 측정 조건이 달라 다를 수 있다(검증 단계 측정 140~179ms). 비교는 항상 이 스크립트끼리의 중앙값으로 한다.

- [x] **Step 6: 커밋** — `git add vitest.config.ts tsconfig.json eslint.config.mjs scripts/perf-idle.mjs scripts/perf-baseline.json && git commit -m "chore(devDogam): 검사 범위 한정 + 유휴 성능 측정 스크립트"`

### Task 2: 검증 스파이크 — 정도전 6파츠 (버림 가능)

**Files:**
- Create: `art/spike/spike_dojeon.py` (블렌더, PNG·`pivots.json` 만), `art/spike/post_spike.py` (python3: 후광·비교용 SVG 복사), `art/spike/check_spike.py` (python3), `art/spike/compare.html`
- Modify: `.gitignore` (`art/spike/out/` 추가)
- Reference: `art/reference/card_b.svg` (승인 시안, 이미 커밋됨)

**Interfaces:**
- Produces: `art/spike/out/parts/{body,head,hat,arm,eyes_open,eyes_closed,mouth}.png`, `art/spike/out/halo/*.png`(배경 안 b 용), `art/spike/out/pivots.json` `{ "head":[x,y], "arm":[x,y] }`(캔버스 px). 이 스파이크 코드는 Track B 에서 재사용하지 않는다. 배운 값만 가져간다.

- [x] **Step 1: `spike_dojeon.py`** — 프리미티브(원기둥·구·박스)로 몸·머리·사모·팔 1개를 만들고 눈(뜬/감은)·입은 잉크색 Emission 커브(컬렉션 `face_ink`, 라인셋 제외)로 머리에 부모 지정. 몸에는 단령색 `#2C5F8D` 외에 깃 `#f4ecd8` 영역을 둔다. Global Constraints 의 렌더 설정·팔레트(linear 변환)·선 굵기 공식을 그대로 쓴다(캔버스 256², 정사영 3/4, `facing:"right"`). 파츠마다 나머지를 `hide_render=True` 로 두고 따로 렌더. 관절 엠프티 `pivot.head`·`pivot.arm` 은 `bpy.context.view_layer.update()` 뒤 `empty.matrix_world.translation` 을 `bpy_extras.object_utils.world_to_camera_view` 로 투영해 캔버스 px 로 `pivots.json` 저장(update 를 안 부르면 카메라 행렬이 갱신 전이라 4px 어긋난다).
- [x] **Step 1b: `post_spike.py <out>`** (python3) — 배경 안 (b) 용으로 각 파츠 알파를 캔버스 5px(표시 2.5px) 팽창한 한지색 후광 PNG 를 `out/halo/` 에, `art/reference/card_b.svg` 와 `public/characters/planner-dojeon.svg` 를 `art/spike/out/ref/` 로 복사(compare.html 이 상대경로로 쓴다).

- [x] **Step 2: 렌더** — Run: `setarch -R blender -b --factory-startup --python-exit-code 1 -P art/spike/spike_dojeon.py -- art/spike/out && python3 art/spike/post_spike.py art/spike/out` / Expected: 종료 코드 0, 파츠 PNG 7장, `out/ref/` 에 SVG 2개.

- [x] **Step 3: `check_spike.py <out>` 작성 후 실행** — 아래 4개를 검사하고 하나라도 어기면 종료 코드 1:
  1. 결정성: 같은 명령으로 `out2` 에 다시 렌더한 PNG 들과 sha256 이 모두 같다.
  2. 색: `body.png` 에서 `#2C5F8D`·`#f4ecd8`·`#1d1611` 이 모두 오차 0 으로 나타나고, 이 세 색이 불투명(α=255) 픽셀의 ≥90% 를 차지한다(나머지는 경계 안티에일리어스).
  3. 선 굵기: 합성본 몸통 높이 중간 가로줄에서 왼쪽 외곽선 폭 = 바깥에서 안쪽으로 채움색이 처음 나오기 직전까지 픽셀들의 `α/255` 합. 이 값이 `0.020×H` 의 ±20% 안.
  4. ±8° 회전 구멍: 팔 파츠를 피벗 기준 ±8° 회전(PIL `BICUBIC`)해 합성. 구멍 = 팔 피벗 반경 12px 안에서 회전 전 합성 α≥128 이고 회전 후 합성 α<128 인 픽셀. 단 회전 전에 팔만 덮고 있던(몸 파츠 α<128) 픽셀은 뺀다. 구멍 0개.

  Run: `setarch -R blender -b --factory-startup --python-exit-code 1 -P art/spike/spike_dojeon.py -- art/spike/out2 && python3 art/spike/check_spike.py art/spike/out art/spike/out2` / Expected: `ALL PASS`

- [x] **Step 4: `compare.html`** — 표시 크기 128px 로 세 열(① `out/ref/card_b.svg` 를 같은 캐릭터 높이로 축소 ② `out/ref/planner-dojeon.svg` ③ 스파이크 파츠 스택, 모두 상대경로)을 두 배경 행 (a) 한지 벽 `#efe4c8` (b) 지금 후벽 `#4A2C2A` + 후광 레이어 위에 놓는다. ③ 은 CSS 만으로 숨쉬기(1.25px, 3.5s), 깜빡임(4.3s), 고개 들기 1회(버튼), 팔 ±8° 왕복을 낸다. `?perf=1` 이면 ③ 만 4개 그린다(매니저 4명 가정).

- [x] **Step 5: 성능 확인** — Run: `python3 -m http.server 8765 -d art/spike` (백그라운드) 후 `node scripts/perf-idle.mjs "http://localhost:8765/compare.html?perf=1"` / Expected: `layouts` 0, `paints` 0, `rafs` 0, `taskMs` ≤ `scripts/perf-baseline.json` 의 `median.taskMs`.

- [x] **Step 6: 커밋** — `git add .gitignore art/spike/*.py art/spike/compare.html && git commit -m "spike(devDogam): 정도전 6파츠 블렌더 렌더 검증"`

- [x] **Step 7: [관문 1] 사용자 판정** — 두 배경 행의 스크린샷, ±8° 회전 때 어깨 확대 스크린샷(이중선 육안 확인 — 스펙 합격 기준 중 자동 검사가 없는 항목), Step 3·5 결과를 보여 주고 묻는다: (1) 이 화풍으로 갈지 아니면 코드 SVG 파츠 대안으로 바꿀지 (2) 배경 (a) 한지 톤 / (b) 진한 후벽+후광. 답을 스펙 §7 에 "[사용자 결정, 날짜]" 로 적고 커밋한다. 대안이면 Track B 를 멈추고 새 계획을 쓴다.

### Task 3: 4인 2D 시트 (관문 2)

**Files:**
- Create: `art/reference/gen_sheet.py`, `art/reference/managers-sheet.svg`

- [x] **Step 1: `gen_sheet.py`** — card_b 와 같은 방식(코드 SVG, 단색+먹선, 노이즈 필터 없이)으로 4명을 3/4 방향, Global Constraints 의 facing·복식·팔레트로 한 장에 그린다. 얼굴은 §5.0 기본값(뜬 눈, 수평 또는 안쪽 끝이 약간 낮은 눈썹, 작은 입). 이순신 갑주는 먹선 대비 **2.5:1 이상**인 밝은 바탕 + 금속색 판 테두리·징 + 적색 술. 같은 시트 아래 줄에 정도전 `done` 얼굴(^^)과 이순신 `reject` 도장 장면을 작게 넣는다.
- [x] **Step 2: 대비 검사** — `gen_sheet.py` 끝에서 각 인물 관복 바탕색과 `#1d1611` 의 WCAG 대비비를 출력하고 2.5 미만이면 예외. Run: `python3 art/reference/gen_sheet.py` / Expected: 4줄 모두 `>= 2.5`.
- [x] **Step 3: 커밋** — `git add art/reference/gen_sheet.py art/reference/managers-sheet.svg && git commit -m "art(devDogam): 매니저 4인 2D 시트"`
- [x] **Step 4: [관문 2] 사용자 승인** — 시트를 보여 주고 얼굴 기본값·복식·소품·이순신 그림 색을 확인받는다. 고친 값은 이 계획의 Global Constraints 와 Task 14~17 에 반영하고 커밋한다.

---

## Track A — 이벤트와 움직임

### Task 4: 훅 수정 (경로·실패 로그·agentId)

**Files:**
- Create: `hooks/_emit.sh` (두 훅이 source 하는 공용 함수)
- Modify: `hooks/on-subagent-start.sh`, `hooks/on-subagent-stop.sh`, `hooks/README.md`, `BACKLOG.md`
- Test: `hooks/hooks.test.ts`

**Interfaces:**
- Produces: `events/stream.jsonl` 한 줄 = `{"id":uuid,"timestamp":ms,"type":"agent_start"|"agent_end","agentName":string,"taskId":string,"agentId"?:string}`. `agentName` 은 훅 입력 그대로(별칭 해석은 앱이 한다). 출력 디렉터리 = `${DEVDOGAM_EVENTS_DIR:-<스크립트 디렉터리>/../events}`.

- [x] **Step 1: 실패 테스트 작성** (`child_process.execFileSync("bash", [script], { input, env })`, 임시 디렉터리를 `DEVDOGAM_EVENTS_DIR` 로)

```ts
it("start: agent_type·agent_id 를 기록", () => {
  run("on-subagent-start.sh", '{"agent_type":"Explore","agent_id":"a-1"}');
  const ev = lastLine();
  expect(ev).toMatchObject({ type: "agent_start", agentName: "Explore", agentId: "a-1" });
  expect(String(ev.timestamp)).toHaveLength(13);
});
it("stop: agent_end 로 기록", () => {
  run("on-subagent-stop.sh", '{"agent_type":"planner-dojeon","agent_id":"p-9"}');
  expect(lastLine()).toMatchObject({ type: "agent_end", agentName: "planner-dojeon", agentId: "p-9" });
});
it("agent_id 가 없으면 agentId 키를 넣지 않는다", () => {
  run("on-subagent-start.sh", '{"agent_type":"my-custom-agent"}');
  expect(lastLine()).not.toHaveProperty("agentId");
});
it("쓰기 실패 시 종료 코드 0 + hook-errors.log 기록", () => {
  mkdirSync(join(dir, "stream.jsonl"));            // 파일 자리에 디렉터리 → append 실패
  const code = runStatus("on-subagent-start.sh", '{"agent_type":"Plan"}');
  expect(code).toBe(0);
  expect(readFileSync(join(dir, "hook-errors.log"), "utf8")).toMatch(/Plan/);
});
it("DEVDOGAM_EVENTS_DIR 미설정 시 <스크립트 폴더>/../events 에 쓴다", () => {
  /* 저장소 파일은 건드리지 않는다: 임시 폴더에 hooks/ 를 만들어 on-subagent-start.sh·_emit.sh 를 복사하고 형제 events/ 를 만든 뒤,
     env 에서 키를 지운 채 복사본을 실행 → 임시 events/stream.jsonl 1줄 */
});
```

- [x] **Step 2: 실패 확인** — Run: `npx vitest run hooks` / Expected: FAIL (지금은 `/home/joon/vibe_ws/...` 에 쓰고 agentId 가 없다)

- [x] **Step 3: 구현** — `hooks/_emit.sh` 에 `emit_event <type>`: stdin JSON 을 jq 로 파싱(`agent_type // agent_name // agentName // tool_name // "unknown"`, `agent_id // empty`), jq 가 없을 때만 기존 grep 폴백. 경로는 `SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"` 기준. append 결과 코드를 **변수에 받아** 실패면 `hook-errors.log` 에 `[시각] append failed (<code>) type=<type> agent=<name>` 기록. 마지막은 항상 `exit 0`. 두 훅은 `source "$SCRIPT_DIR/_emit.sh"; emit_event agent_start|agent_end` 만 남긴다.

- [x] **Step 4: 통과 확인** — Run: `npx vitest run hooks` / Expected: 5 passed

- [x] **Step 5: 문서** — `hooks/README.md` 의 경로를 새 규칙으로, 등록 예시는 `~/.claude/settings.json` 의 `SubagentStart`/`SubagentStop` 에 `/home/joon/code/ai-tools/devDogam/hooks/on-subagent-*.sh` (Task 11 에서 승인 후 적용한다고 명시). `BACKLOG.md` 에 항목 **S** "SSE 재연결 시 마지막 id 를 쿼리로 넘겨 재전송(`EventSource` 는 새로 만들면 Last-Event-ID 를 안 보낸다)" P1 과 기록 이력 1줄 추가.

- [x] **Step 6: 커밋** — `git add hooks BACKLOG.md && git commit -m "fix(devDogam): 훅 출력 경로·실패 로그·agentId 기록"`

### Task 5: 재생 시나리오 6종 + 재생 스크립트

**Files:**
- Create: `scripts/replay-scenarios.json`, `scripts/replay-events.mjs`
- Test: `scripts/replay-events.test.mjs`

**Interfaces:**
- Produces: `replay-scenarios.json` = `Scenario[]`, `Scenario = { name: string; description: string; steps: { at: number; type: "agent_start"|"agent_end"|"connection"; agentName?: string; agentId?: string }[] }` (`at` = 시작 기준 ms). Task 7 테스트가 같은 파일을 import 한다.
- Produces: `node scripts/replay-events.mjs --scenario <name> [--speed <배속, 기본 1>] [--out <경로, 기본 events/stream.jsonl>] [--list]`. 이벤트 줄 형식은 Task 4 와 같다(`taskId: "replay-<name>"`). `connection` 단계는 쓰지 않고 `브라우저 개발자도구 Network 에서 Offline→Online 전환` 안내를 stderr 에 출력한다.

- [x] **Step 1: 시나리오 JSON** — 이름과 단계:
  - `explore-parallel`: Explore start a1@0, a2@100, a3@200 / end a1@5000, a2@6000, a3@7000
  - `nested-delegation`: planner-dojeon start p1@0 / planning-hojo start h1@1000 end@3000 / docs-sagwan start s1@2000 end@4000 / planner-dojeon end p1@6000
  - `long-task`: general-purpose start g1@0 / end g1@600000
  - `disconnect`: planner-dojeon start p1@0 / connection@3000 / planner-dojeon end p1@5000
  - `all-four-end`: 4 매니저 start@0 (각자 id) / 모두 end@10000
  - `same-manager-consecutive`: reviewer-sunsin start r1@0 end@1000, start r2@1500 end@2000, start r3@2500 end@3000
- [x] **Step 2: 실패 테스트** — `--out` 을 임시 파일로, `--speed 1000` 으로 `nested-delegation` 실행 → 6줄, 타입 순서 `start,start,start,end,end,end`, 모든 줄 `taskId === "replay-nested-delegation"`, `agentId` 가 JSON 과 같다. `--list` 는 6개 이름을 출력. 없는 이름이면 종료 코드 1.
- [x] **Step 3: 실패 확인** — Run: `npx vitest run scripts` / Expected: FAIL (파일 없음)
- [x] **Step 4: 구현** — 단계를 `at` 오름차순으로 안정 정렬한 뒤, 단계 간 `(at차이)/speed` ms 대기 후 `fs.appendFileSync`. id 는 `crypto.randomUUID()`.
- [x] **Step 5: 통과 확인** — Run: `npx vitest run scripts` / Expected: PASS
- [x] **Step 6: 커밋** — `git add scripts/replay-* && git commit -m "feat(devDogam): 이벤트 재생 시나리오 6종과 재생 스크립트"`

### Task 6: 월드 리듀서 ① — 집계·바쁨·불림·국궁 요청

**Files:**
- Create: `src/lib/rig/constants.ts`, `src/lib/rig/types.ts`(월드 타입 부분), `src/lib/rig/world.ts`
- Modify: `src/types/events.ts` — `AgentEvent` 에 `agentId?: string; // 훅 agent_id (Task 4)` 추가
- Test: `src/lib/rig/world.test.ts`

**Interfaces:**
- Consumes: `resolveAgentName`, `CHARACTERS` (`src/lib/characters.ts`), `AgentEvent` (`src/types/events.ts`)
- Produces (`types.ts`):
```ts
export type ManagerName = "planner-dojeon" | "implementer-yeongsil" | "reviewer-sunsin" | "ideator-yagyong";
export const MANAGER_NAMES: readonly ManagerName[];
export type BodyState = "idle" | "summoned" | "working" | "report" | "done" | "reject";
export interface ManagerState { body: BodyState; since: number; until: number | null; animate: boolean }
export interface RunEntry { key: string | null; at: number }            // key = agentId, 없으면 null
export interface BowRequest { name: ManagerName; requestedAt: number }
export interface Scenario { name: string; description: string; steps: { at: number; type: "agent_start" | "agent_end" | "connection"; agentName?: string; agentId?: string }[] }
export interface World {
  hidden: boolean;
  managers: Record<ManagerName, ManagerState>;
  running: Record<string, RunEntry[]>;                                   // 해석된 에이전트 이름별
  carpet: { owner: ManagerName | null; queue: BowRequest[]; lastBower: ManagerName | null };
  seen: string[];                                                       // 최근 이벤트 id, 최대 SEEN_IDS_CAP
}
export type WorldInput =
  | { kind: "event"; event: AgentEvent; now: number }
  | { kind: "tick"; now: number }
  | { kind: "visibility"; hidden: boolean; now: number }
  | { kind: "connection"; now: number }
  | { kind: "mock"; action: "done" | "reject"; name?: ManagerName; now: number };
```
- Produces (`world.ts`): `createWorld(now: number): World` · `reduce(w: World, i: WorldInput): World`(입력 객체를 바꾸지 않는다) · `busy(w: World, m: ManagerName): number` · `activeDojes(w: World, m: ManagerName): string[]` · `nextDeadline(w: World): number | null`
- Produces (`constants.ts`): "이 계획이 정한 값" 표의 시간 상수 전부 + `SEEN_IDS_CAP = 500` + `BLINK_PERIOD_S: Record<ManagerName, number>` + `DISPLAY_BOX = { w: 128, h: 128 }`.

규칙(이 Task 범위):
- `agent_start`: 이름 해석 → `CHARACTERS` 에 없거나, 매니저도 아니고 `parent` 도 없으면(`king`) 무시. 매니저 m = 자신(매니저) 또는 `parent`. `running[name]` 에 `{key: agentId ?? null, at: now}` 추가(같은 key 가 이미 있으면 추가 안 함). `busy(m)` 이 0→1 이고 m 이 `idle`/`done`/`reject` 면 `summoned`(until = now+SUMMON_MS, animate = !hidden). m 이 대기열에 있으면 대기 취소.
- `agent_end`: agentId 가 있으면 그 key 항목 제거, 없으면 key=null 인 가장 오래된 항목 제거. 지울 항목이 없으면 **무시**(국궁 없음). `busy(m)` 이 1+→0 이 되면 m 이 `working` 이면 `idle` 로 바꾸고(대기 중 자세 = 기본 상태, §5.3 카펫 4. `summoned`·`done`·`reject` 는 until 까지 유지) 국궁 요청(카펫 규칙은 Task 7. 이 Task 에서는 `carpet.queue` 에 넣기까지만).
- 모든 이벤트는 `seen` 에 id 가 있으면 무시, 처리 후 id 추가(최대 500, 오래된 것부터 버림).
- `busy(m)` = `running[m].length` + m 휘하 도제들의 `running[d].length` 합.

- [x] **Step 1: 실패 테스트**

```ts
const t0 = 1_000_000;
const ev = (type: AgentEventType, agentName: string, extra: { at?: number; id?: string; agentId?: string } = {}): WorldInput => ({
  kind: "event", now: t0 + (extra.at ?? 0),
  event: { id: extra.id ?? `${type}-${agentName}-${extra.agentId ?? ""}-${extra.at ?? 0}`, timestamp: 0, type, agentName, taskId: "t", agentId: extra.agentId } });
// 국궁 요청 판정: Task 7 이 카펫 배정을 넣으면 빈 카펫에서는 바로 report 가 되므로 queue 만 보면 안 된다
const isBowRequested = (w: World, m: ManagerName) => w.carpet.queue.some(r => r.name === m) || w.carpet.owner === m;

it("Explore 3개 병렬: 첫 종료에서 바쁨이 0 이 되지 않는다", () => {
  let w = createWorld(t0);
  for (const id of ["a1","a2","a3"]) w = reduce(w, ev("agent_start","Explore",{agentId:id}));
  expect(busy(w,"ideator-yagyong")).toBe(3);
  w = reduce(w, ev("agent_end","Explore",{agentId:"a1",at:5000}));
  expect(busy(w,"ideator-yagyong")).toBe(2);
  expect(isBowRequested(w,"ideator-yagyong")).toBe(false);
});
it("0→1 에서 summoned, until = now+400", () => {
  const w = reduce(createWorld(t0), ev("agent_start","planner-dojeon",{agentId:"p1"}));
  expect(w.managers["planner-dojeon"]).toMatchObject({ body:"summoned", until: t0+400, animate:true });
});
it("중첩 위임: 국궁 요청은 매니저 end 에서 1건", () => { /* p1 start, hojo start/end, sagwan start/end → isBowRequested false; p1 end → true */ });
it("도제만 불려도 부모 매니저가 summoned 되고 끝나면 국궁 요청", () => { /* security-chukhu start/end → reviewer-sunsin */ });
it("카운터 모드(agentId 없음)도 0 아래로 내려가지 않는다", () => { /* start 1, end 2 → busy 0, 요청 1건 */ });
it("진행 수 0 에서 온 agent_end 는 무시", () => { /* 새 월드에 end → 요청 없음, 상태 idle */ });
it("처음 보는 이름·king 은 무시", () => { /* my-custom-agent, unknown, king start/end → 모든 매니저 idle, running 비어 있음 */ });
it("working 중 busy 가 0 이 되면 idle 로 바뀌고 요청 1건", () => { /* p1 start 뒤 managers["planner-dojeon"].body 를 "working" 으로 직접 바꾼 월드에 p1 end → body "idle", isBowRequested true */ });
it("같은 id 이벤트 두 번은 한 번만 센다", () => { /* 같은 id 로 start 2번 → busy 1 */ });
it("activeDojes 는 진행 중인 도제만", () => { /* hojo start, sagwan start/end → ["planning-hojo"] */ });
it("reduce 는 입력 월드를 바꾸지 않는다", () => { /* structuredClone 비교 */ });
```

- [x] **Step 2: 실패 확인** — Run: `npx vitest run src/lib/rig` / Expected: FAIL (모듈 없음)
- [x] **Step 3: 구현** — 위 규칙대로. `nextDeadline` = min(매니저 `until` 들, `running` 전체에서 가장 오래된 `at` + `ACTIVE_SAFETY_CAP_MS`), 둘 다 없으면 null. 새 매니저 상태의 `animate` 기본값은 `!w.hidden`.
- [x] **Step 4: 통과 확인** — Run: `npx vitest run src/lib/rig` / Expected: PASS
- [x] **Step 5: 커밋** — `git add src/lib/rig && git commit -m "feat(devDogam): 매니저 월드 리듀서 — 진행 수 집계와 국궁 요청"`

### Task 7: 월드 리듀서 ② — 시간·카펫·숨은 탭·리셋·mock

**Files:**
- Modify: `src/lib/rig/world.ts`
- Create: `src/lib/rig/testing.ts` (테스트 전용 실행기)
- Test: `src/lib/rig/world.test.ts`, `src/lib/rig/scenarios.test.ts`

**Interfaces:**
- Consumes: Task 6 전부, `scripts/replay-scenarios.json`
- Produces (`testing.ts`): `export const T0 = 1_000_000` · `runScenario(s: Scenario, opts?: { tickMs?: number; until?: number; hiddenRanges?: [number, number][] }): { bows: { name: ManagerName; at: number; animate: boolean }[]; world: World }` — 시나리오 `at` 은 `T0` 기준. `tickMs`(기본 100) 간격으로 `tick` 을 넣고, 같은 시각에는 event 를 먼저, tick 을 나중에 넣는다. 매 입력 뒤 매니저가 **report 에 들어가거나 report 인 채 `since` 가 바뀐 순간**을 `bows` 에 기록(report→report 연속 국궁도 센다). `connection` 단계는 `connection` 입력으로. JSON 은 `scenarios as Scenario[]` 로 import.

규칙:
- `tick(now)`: `until ≤ now` 인 매니저 종료 처리 — `summoned`·`done`·`reject` → `busy>0 ? working : idle`. `report` → 같은 기본 상태로, `carpet.owner = null`, `lastBower = m`. 그 뒤 `running` 에서 `now - at > ACTIVE_SAFETY_CAP_MS` 항목 제거(이걸로 0 이 되면 국궁 없이 기본 상태). 마지막에 카펫 배정.
- 카펫 배정(`event`·`tick`·`visibility` 처리 끝에 매번): `owner === null` 이고 대기열이 있으면 앞에서 꺼낸다. `w.hidden` 이거나 꺼낸 요청이 `now - requestedAt > STALE_BOW_MS` 이면 애니 없이 기본 상태만 반영하고 다음을 본다. 아니면 그 매니저 `report`(until = now+REPORT_MS, animate=true), `owner = m`. `summoned` 중이어도 `report` 가 덮는다.
- 요청 넣기: 같은 매니저 요청이 이미 있으면 합친다(1건 유지). 그 매니저가 `lastBower` 면 맨 뒤로 옮긴다. 이미 `report` 중인 매니저의 새 요청은 대기열에 들어가 현재 국궁이 끝난 뒤 처리된다.
- `visibility(hidden:true)`: `hidden=true`, 대기열을 바로 애니 없이 접는다. 숨김 동안 생기는 국궁 요청은 대기열에 넣지 않고 기본 상태만 반영. `visibility(hidden:false)`: `hidden=false`, 대기열을 접고, **report 중인 owner 도 애니 없이 기본 상태로 끝낸다**(`owner=null`. 숨김 중 rAF 가 멈춰 framer 이동과 `until` 이 어긋나기 때문), 그 뒤 `tick(now)` 과 같은 처리.
- `connection`: 4명 `idle`(animate=false — 1회성 전이만 없다는 뜻이고 숨쉬기·깜빡임은 돈다), `running = {}`, 카펫 비움. `seen` 은 유지.
- `mock done`: `name` 이 있으면 그 매니저, 없으면 `report`·`summoned` 가 아닌 전원 → `done`(until = now+DONE_MS). `mock reject`: `reviewer-sunsin` 만, `report` 중이 아닐 때 `reject`(until = now+REJECT_MS). 다른 `name` 이면 무시. `event` 의 `task_end` 는 `mock done`(name 없음)과 같게 처리.

- [x] **Step 1: 실패 테스트 — 시나리오 6종** (`scenarios.test.ts`)

```ts
const S = (n) => scenarios.find(s => s.name === n)!;
it("explore-parallel: 정약용 국궁 1번, 7000ms 이후", () => {
  const { bows } = runScenario(S("explore-parallel"));
  expect(bows).toEqual([{ name: "ideator-yagyong", at: t0 + 7000, animate: true }]);
});
it("nested-delegation: 정도전 국궁 1번", () => expect(runScenario(S("nested-delegation")).bows.map(b=>b.name)).toEqual(["planner-dojeon"]));
it("long-task: 90초·5분·9분 시점에 working, 끝에 국궁 1번", () => { /* until 옵션으로 중간 상태 확인 */ });
it("disconnect: 리셋 뒤 늦은 end 는 무시 → 국궁 0번", () => expect(runScenario(S("disconnect")).bows).toEqual([]));
it("all-four-end: 4번, 시작 간격 ≥ 2400ms, 모두 animate", () => { /* 차례로 2400 간격, 겹침 없음 */ });
it("same-manager-consecutive: 이순신 국궁 정확히 2번", () => expect(runScenario(S("same-manager-consecutive")).bows).toHaveLength(2));
```

- [x] **Step 2: 실패 테스트 — 개별 규칙** (`world.test.ts` 에 추가)
  - start@0 → end@100: `report` 가 `summoned` 를 덮어 t0+100 에 시작, 국궁 1번(Review Focus 3).
  - 숨김 상태에서 4명 종료 → `visibility(false)` 후 `bows` 0, 4명 `idle`, `animate:false`(Review Focus 1).
  - 숨기기 전부터 대기하던 요청: 정도전 report 중 장영실 대기 → `visibility(true)` → 대기열 비고 장영실 `idle`. 이어서 `visibility(false)` → 정도전도 report 가 끝나 `idle`, `owner === null`.
  - working 만 있는 월드: start@0 뒤 `nextDeadline === t0 + 1_800_000`.
  - 대기 10초 초과(타이머가 늦게 돈 경우): 정도전 report 중 장영실 end@t0+500 → 다음 `tick` 을 t0+15000 에 넣는다 → 장영실은 애니 없이 `idle`, `bows` 1개(정도전만). 매니저가 4명뿐이라 정상 타이머로는 대기가 최대 7.2초다.
  - 대기 중 다시 바빠지면 대기 취소: 정도전 report 중 장영실 end(대기) → 장영실 start → 정도전 종료 뒤 장영실 국궁 없음, `working`.
  - 30분 상한: start 뒤 tick(t0+30분+1) → busy 0, 국궁 없음, `idle`.
  - `mock reject` 에 `name:"planner-dojeon"` → 변화 없음. 이순신 → `reject`, 1600ms 뒤 `idle`.
  - `nextDeadline`: report 중이면 그 `until`.
- [x] **Step 3: 실패 확인** — Run: `npx vitest run src/lib/rig` / Expected: 새 테스트 FAIL
- [x] **Step 4: 구현**
- [x] **Step 5: 통과 확인** — Run: `npx vitest run` / Expected: 전체 PASS
- [x] **Step 6: 커밋** — `git add src/lib/rig && git commit -m "feat(devDogam): 카펫 대기열·시간 전이·숨은 탭·리셋 규칙"`

### Task 8: 월드 스토어와 드라이버 (이벤트·연결·타이머·가시성 연결)

**Files:**
- Create: `src/stores/worldStore.ts`, `src/lib/rig/worldDriver.ts`, `src/lib/rig/useWorldDriver.ts`
- Modify: `src/stores/eventStore.ts`, `src/stores/eventStore.test.ts`
- Test: `src/lib/rig/worldDriver.test.ts`, `src/stores/eventStore.test.ts`

**Interfaces:**
- Consumes: `createWorld`, `reduce`, `nextDeadline` (Task 6·7), `ACTIVE_SAFETY_CAP_MS`
- Produces:
  - `eventStore` 에 `lastEvent: AgentEvent | null`(addEvent 가 해석된 이벤트로 매번 새로 설정), `connectionEpoch: number`(`setConnected(true)` 마다 +1), `resetActive(): void`(activeManagers·activeDojes·dojeLastSeen 비움). `STALE_DOJE_MS` 를 `ACTIVE_SAFETY_CAP_MS` 로 교체.
  - `useWorldStore = create<{ world: World; dispatch(i: WorldInput): void }>()`, 초기 `createWorld(0)`.
  - `startWorldDriver(deps: WorldDriverDeps): () => void`
```ts
export interface WorldDriverDeps {
  now(): number;
  dispatch(i: WorldInput): void;
  getWorld(): World;
  subscribeWorld(cb: () => void): () => void;
  subscribeEvent(cb: (e: AgentEvent) => void): () => void;      // addEvent 1회당 1번
  subscribeConnectionOpen(cb: () => void): () => void;           // epoch 증가마다
  isHidden(): boolean;
  subscribeVisibility(cb: () => void): () => void;
  setTimer(fn: () => void, ms: number): unknown;
  clearTimer(h: unknown): void;
  resetActive(): void;
}
```
  - `useWorldDriver(): void` — 위 deps 를 실제 store·`document`·`setTimeout` 으로 채워 `useEffect` 안에서 시작·정리.

- [x] **Step 1: 실패 테스트** (가짜 deps + `vi.useFakeTimers()`)
  - 시작 시 `visibility` 입력 1번(현재 `isHidden()` 값).
  - 이벤트 콜백 → `{kind:"event", event, now}` 디스패치.
  - 연결 열림 → `connection` 디스패치 + `resetActive()` 1번.
  - 월드 변경 후 타이머는 **항상 1개**: `nextDeadline` 이 t+400 이면 400ms 뒤 `tick` 1번, 그 사이 월드가 다시 바뀌면 이전 타이머 해제.
  - `tick` 을 디스패치한 뒤에는 월드 참조가 바뀌지 않았어도 `nextDeadline` 으로 타이머를 다시 건다(타이머가 1ms 일찍 깨 아무것도 안 바뀐 경우).
  - `nextDeadline` 이 null 이면 타이머 없음. 과거 시각이면 0ms.
  - 정리 함수 호출 뒤에는 어떤 디스패치도 없다.
  - `eventStore.test.ts`: `lastEvent.agentName` 이 해석된 이름(`Explore` → `research-jeja`), `connectionEpoch` 증가, `resetActive` 동작, 기존 5분 stale 테스트를 30분(`ACTIVE_SAFETY_CAP_MS`) 기준으로 수정.
- [x] **Step 2: 실패 확인** — Run: `npx vitest run src` / Expected: FAIL
- [x] **Step 3: 구현** — `subscribeEvent` 는 `useEventStore.subscribe` 로 `lastEvent` 참조가 바뀔 때만 호출. `subscribeConnectionOpen` 은 `connectionEpoch` 증가 때만.
- [x] **Step 4: 통과 확인** — Run: `npx vitest run` / Expected: 전체 PASS
- [x] **Step 5: 커밋** — `git add src && git commit -m "feat(devDogam): 월드 스토어·드라이버 — 이벤트 단위 입력, 재연결 리셋, 단일 타이머"`

### Task 9: `RiggedCharacter` — SSR 이미지 스택 + CSS 루프

**Files:**
- Modify: `src/lib/rig/types.ts` (rig 타입 추가)
- Create: `src/data/rigs/index.ts`, `src/components/characters/RiggedCharacter.tsx`, `src/components/characters/RiggedCharacter.module.css`
- Test: `src/components/characters/RiggedCharacter.test.tsx`, `src/components/characters/__fixtures__/rig.fixture.json`

**Interfaces:**
- Produces (`types.ts`, Track B 의 `postprocess.py` 가 이 형식 그대로 JSON 을 쓴다):
```ts
export type RigGroup = "body" | "head" | "armFront" | "armBack" | "prop";
export type RigRole = "eyes-open" | "eyes-closed" | "eyes-happy" | "mouth" | "mouth-open" | "scroll" | "seal" | "seal-mark" | "halo";
export interface RigPart { id: string; src: string; z: number; group: RigGroup; role?: RigRole }
export interface RigData {
  name: ManagerName; facing: "left" | "right";
  canvas: { w: number; h: number }; display: { w: number; h: number };
  pivots: Record<RigGroup, [number, number]>;                       // 캔버스 px, 원점 좌상단
  parts: RigPart[];
  bow: { src: string; frames: number; frameW: number; frameH: number } | null;   // frameW/H = 캔버스 px, 표시 = display
}
```
- Produces: `RIGS: Partial<Record<ManagerName, RigData>>` (`src/data/rigs/index.ts`, 지금은 `{}`. Track B 에서 생성 스크립트가 덮어쓴다. 파일 첫 줄 `// 자동 생성: art/blender/scripts/postprocess.py — 직접 고치지 말 것`, 항목은 `import j from "./<name>.json"` + `j as RigData`).
- Produces: `<RiggedCharacter name={ManagerName} state={ManagerState} rig?={RigData} />` — `rig` 를 안 주면 `RIGS[name]`. 루트 `<div role="img" aria-label={displayName} data-state={body} data-face={face} data-animate={animate}>` 크기 = `DISPLAY_BOX`, CSS 변수 `--blink: <BLINK_PERIOD_S>s`, `--fw: <display.w>px`.

동작:
- 파츠: 각 파츠는 박스 전체를 덮는 `<img width height alt="" draggable={false}>`, `style={{ zIndex: z, transformOrigin: "<pivot.x/canvas.w*100>% <pivot.y/canvas.h*100>%" }}`, `data-group`·`data-role`. DOM 중첩 없음.
- 얼굴 채널 `face`: `done` → `happy`, `summoned` → `talk`, 그 외 `rest`. CSS 가 `eyes-*`·`mouth*` 표시를 고른다.
- CSS(모두 transform/opacity, `animation` 만):
  - **한 img 에 걸리는 애니메이션은 한 규칙의 쉼표 목록으로 합친다**(`animation` 단축 속성은 cascade 에서 하나만 이긴다). 예: 머리 그룹의 `eyes-closed` 는 `animation: breathe 3.5s ease-in-out infinite, blink var(--blink) step-end infinite`.
  - 숨쉬기는 **모든 그룹**(body·head·armFront·armBack·prop)에 같은 `breathe` 키프레임(translateY 0 → −1.25px): `idle` 3.5s, `working` 2.8s. `working` 의 `prop` 그룹은 translate 와 rotate ±2° 를 합친 `breathe-rock` 키프레임 하나로.
  - `eyes-closed` 는 기본 숨김, `--blink` 주기로 마지막 2.5% 구간만 표시(`eyes-open` 은 반대).
  - `summoned`: 머리 rotate −3°·몸 −1px 0.4s ease-in-out 1회, `mouth-open` 2회 깜빡.
  - `done`: 머리 끄덕임 1회 0.6s(rotate ≤4°).
  - `reject`: `scroll` 0~0.4s 페이드 인, `seal` 0.4~0.8s 내려찍기(scale 최대 1.05), `seal-mark` 0.8s 부터 표시, 화면 흔들림 없음.
  - `report`: 2.4s 타임라인. 파츠는 0~20.8% 와 79.2~100% 에만 보이고, 시트 래퍼는 그 사이에만 보인다. 시트 스트립(`width = frames × display.w`)은 20.8%→45.8% 동안 `steps(11)` 로 프레임 0→11, 45.8%→62.5% 정지, 62.5%→79.2% 동안 11→0 (`translateX(calc(var(--fw) * -k))`). `bow === null` 이면 시트 없이 파츠가 그대로 남는다(폴백).
  - **애니메이션이 없을 때의 기본 스타일 = 최종 상태**: 시트 래퍼는 기본 숨김, 파츠는 기본 보임, `reject` 상태의 `scroll`·`seal-mark` 는 기본 보임. 키프레임은 `animation-fill-mode: backwards` 로 시작 상태만 만든다. 그래야 애니를 끄면 바로 최종 상태가 보인다.
  - `data-animate="false"` 는 1회성 타임라인(summoned·report·done·reject)만 끈다. `@media (prefers-reduced-motion: reduce)` 는 숨쉬기·깜빡임까지 모두 끈다.
- 시트는 마운트 시 `new Image(); img.src = bow.src; img.decode()` 로 미리 디코딩.
- 폴백(rig 없음): 같은 박스에 `<img src="/characters/<name>.svg" width=128 height=128 data-group="body">` 하나. 숨쉬기 CSS 가 그대로 적용된다.

- [x] **Step 1: 실패 테스트** (`react-dom/server` 의 `renderToString`, node 환경 그대로)

```tsx
it("rig 이 있으면 파츠 수만큼 img, 박스 128×128, zIndex·transformOrigin", () => {
  const html = renderToString(<RiggedCharacter name="planner-dojeon" state={idle} rig={fixture as RigData} />);
  expect(html.match(/<img/g)).toHaveLength(fixture.parts.length + 1);   // +1 = 시트
  expect(html).toContain('data-state="idle"');
  expect(html).toMatch(/width:128px;height:128px/);
  expect(html).toContain("transform-origin:50% 25%");                  // fixture head 피벗 (128,64)/256
});
it("rig 이 없으면 같은 박스의 SVG 폴백", () => { /* RIGS 비어 있음 → src="/characters/reviewer-sunsin.svg", 128 */ });
it("done 이면 data-face=happy, summoned 이면 talk", () => { /* … */ });
it("animate=false 면 data-animate=\"false\"", () => { /* … */ });
it("CSS: 머리 그룹 eyes-closed 규칙에 breathe 와 blink 가 한 animation 목록에 함께 있다", () => {
  /* RiggedCharacter.module.css 를 문자열로 읽어 정규식으로 확인 */
});
it("bow 가 null 이면 시트 img 를 출력하지 않는다", () => { /* … */ });
```

- [x] **Step 2: 실패 확인** — Run: `npx vitest run src/components` / Expected: FAIL (모듈 없음. vitest 2 의 esbuild 는 tsconfig `jsx: preserve` 와 무관하게 .tsx 를 변환하지만, 변환 오류가 나면 `vitest.config.ts` 에 `esbuild: { jsx: "automatic" }` 을 넣는다)
- [x] **Step 3: 구현** — 위 동작대로. framer-motion 은 이 컴포넌트에서 쓰지 않는다.
- [x] **Step 4: 통과 확인** — Run: `npx vitest run` / Expected: 전체 PASS. Run: `npx tsc --noEmit && npm run lint` / Expected: 오류 0.
- [x] **Step 5: 커밋** — `git add src && git commit -m "feat(devDogam): RiggedCharacter — SSR 이미지 스택과 CSS 루프"`

### Task 10: 매니저·페이지 통합 (월드 구동, 카펫 위치, 겹침, 접지 타원, mock)

**Files:**
- Create: `src/lib/rig/layout.ts`
- Modify: `src/components/characters/ManagerCharacter.tsx`, `src/app/page.tsx`, `src/components/input/KingInput.tsx`
- Modify (관문 1 이 (a) 일 때만): `src/components/background/IlwolObongdo.tsx`
- Test: `src/lib/rig/layout.test.ts`

**Interfaces:**
- Consumes: `useWorldStore`, `useWorldDriver`, `busy`, `activeDojes`, `RiggedCharacter`, 상수
- Produces (`layout.ts`):
```ts
export interface Slot { name: ManagerName; side: "left" | "right"; left: number; top: number }   // 0~1 비율
export const MANAGER_SLOTS: readonly Slot[];   // page.tsx MANAGER_LAYOUT 의 값 그대로(35/70, 15/88, 85/88, 65/70)
export function carpetTarget(slot: Slot, box: { w: number; h: number }, section: { w: number; h: number }): { dx: number; dy: number };
export function managerZ(slot: Slot, body: BodyState): number;   // 뒷줄 10, 앞줄 12, report 25
export const LABEL_H = 24;        // 매니저 이름 라벨(박스 아래 absolute)
export const KING_LABEL_H = 36;   // 임금 이름 라벨(KingCharacter 열 안, 실측 후 갱신)
```

- [x] **Step 1: 실패 테스트** (`layout.test.ts`)

```ts
const box = { w: 128, h: 128 };
for (const section of [{ w: 1280, h: 640 }, { w: 1366, h: 600 }]) {
  it(`${section.w}×${section.h}: 국궁 위치가 임금 박스와 겹치지 않는다`, () => {
    for (const s of MANAGER_SLOTS) {
      const { dx, dy } = carpetTarget(s, box, section);
      const feetX = s.left * section.w + dx, feetY = s.top * section.h + dy;
      // 래퍼 높이 = 박스(라벨은 박스 아래 absolute). 라벨 영역까지 포함해 검사한다
      const bower = { x0: feetX - box.w / 2, x1: feetX + box.w / 2, y0: feetY - box.h, y1: feetY + LABEL_H };
      // 임금 래퍼는 아바타 80 + 이름 라벨을 품은 열 전체가 0.45H 에 바닥을 붙인다
      const king = { x0: section.w / 2 - 40, x1: section.w / 2 + 40, y0: 0.45 * section.h - 80 - KING_LABEL_H, y1: 0.45 * section.h };
      expect(overlaps(bower, king)).toBe(false);
      for (const o of MANAGER_SLOTS.filter(o => o.name !== s.name)) {
        const ox = o.left * section.w, oy = o.top * section.h;
        expect(overlaps(bower, { x0: ox - box.w / 2, x1: ox + box.w / 2, y0: oy - box.h, y1: oy + LABEL_H })).toBe(false);
      }
      expect(bower.x0 >= 0 && bower.x1 <= section.w && bower.y1 <= section.h).toBe(true);
    }
  });
}
it("섹션 폭이 2배면 dx 도 2배(중앙선까지 거리에 비례)", () => { /* 1280 vs 2560 */ });
it("left 매니저는 dx>0, right 매니저는 dx<0", () => { /* … */ });
it("managerZ: report 25 > 임금 20 > 앞줄 12 > 뒷줄 10", () => { /* … */ });
```

- [x] **Step 2: 실패 확인** — Run: `npx vitest run src/lib/rig/layout.test.ts` / Expected: FAIL
- [x] **Step 3: `layout.ts` 구현** — "이 계획이 정한 값"의 카펫 위치 공식: `dx = 0.5×W − left×W`, `dy = 0.45×H + 1.1×box.h − top×H`.
- [x] **Step 4: 통과 확인** — Run: `npx vitest run src/lib/rig/layout.test.ts` / Expected: PASS
- [x] **Step 5: `ManagerCharacter` 수정**
  - props 를 `{ slot: Slot; state: ManagerState; busy: number; dojes: string[]; message?: string; section: {w,h} }` 로 바꾼다.
  - 바깥 `motion.div` 변형은 **x/y 만**: `report && animate` 일 때 `x: [0, dx, dx, 0]`, `y: [0, dy, dy, 0]`, `times: [0, 500/2400, 1900/2400, 1]`, `duration: 2.4`, `ease: "easeInOut"`. 그 밖에는 `{x:0, y:0}`. `scaleY`·`rotate` 삭제. `getBowVariants` 삭제.
  - 이름 라벨을 박스 아래 `position:absolute; top:100%` 로 옮기고 도제 클러스터의 `paddingBottom` 을 없앤다(래퍼 높이 = 128).
  - report 일 때 `RiggedCharacter` 와 바깥 `motion.div` 에 `key={state.since}` 를 준다(같은 매니저의 연속 국궁도 처음부터 재생).
  - 말풍선: report 중에는 같은 2.4s 타임라인에서 시작 +1100~1500ms 에만 보이는 CSS visibility 키프레임(`data-phase="report"`), 그 밖에는 지금처럼.
  - `CharacterAvatar` 와 box-shadow 링 대신 `RiggedCharacter` + 발밑 타원 2개: 먹색 12% 고정 타원, `hex` 타원(opacity `busy>0 ? 0.35 : 0`, `transition: opacity .6s`). 두 타원 크기 `0.7×box.w` × `0.16×box.w`.
  - 도제 클러스터는 `dojes` prop 으로(월드에서 파생). 말풍선·이름 라벨은 그대로.
- [x] **Step 6: `page.tsx` 수정**
  - `<main>` 안을 `<MotionConfig reducedMotion="user">` 로 감싼다. `useWorldDriver()` 호출.
  - 매니저 루프를 `MANAGER_SLOTS` 로, 래퍼 `zIndex: managerZ(slot, state.body)`. `MANAGER_LAYOUT` 과 `managerBowing` 삭제.
  - 섹션 크기는 `ResizeObserver` 로 재서 state 로 보관(SSR 기본값 `{w:1280,h:640}`).
  - `isActive` = 4명 중 `busy>0` 이 하나라도 있는지. `activeCount` = 4명 `busy` 합. 두루마리 제목 로직은 그대로.
- [x] **Step 6b: 배경 (관문 1 이 (a) 일 때만)** — `IlwolObongdo.tsx` 의 후벽·마루 색을 한지 톤(`#efe4c8`·`#e8d9b5` 계열)으로 바꾼다. (b) 면 이 단계를 건너뛴다(후광은 Task 14 에서 파츠로 굽는다).
- [x] **Step 7: `KingInput` 에 mock 버튼** — `process.env.NODE_ENV !== "production"` 일 때만 "완료(모의)"(`{kind:"mock", action:"done", now}`)와 "반려(모의)"(`{kind:"mock", action:"reject", name:"reviewer-sunsin", now}`) 버튼 2개.
- [x] **Step 8: 화면 확인** — `npm run dev` 띄우고 브라우저(1280×800, 1366×768 두 크기)에서: `node scripts/replay-events.mjs --scenario all-four-end --speed 2` → 4명이 차례로 불림→작업→카펫 이동·복귀(폴백 SVG 라 절 깊이는 없음), 겹침 없음. `nested-delegation` → 정도전 이동 1번. mock 버튼 2개 동작. 콘솔 오류·hydration 경고 0.
- [x] **Step 9: 전체 검사** — Run: `npx vitest run && npx tsc --noEmit && npm run lint && npm run build` / Expected: 모두 통과.
- [x] **Step 10: 커밋** — `git add src && git commit -m "feat(devDogam): 매니저를 월드 상태로 구동 — 카펫 위치 비례·겹침 순서·접지 타원·mock 버튼"`

### Task 11: [관문 3] 훅 등록과 실제 이벤트 확인

**Files:**
- Modify (사용자 승인 후): `~/.claude/settings.json`

- [x] **Step 1: 승인 요청** — 사용자에게 바꿀 내용을 그대로 보여 주고 묻는다: `SubagentStart`·`SubagentStop` 에 `{"matcher": ".*", "hooks": [{"type": "command", "command": "/home/joon/code/ai-tools/devDogam/hooks/on-subagent-start.sh"}]}`(stop 도 같은 형식) 추가. 승인이 없으면 이 Task 를 건너뛰고 재생 스크립트로만 검증한다.
- [x] **Step 2: 적용** — `cp ~/.claude/settings.json ~/.claude/settings.json.bak-<날짜>` 후 jq 로 기존 `hooks` 를 보존하며 두 키에 항목을 **추가**한다(기존 값을 덮지 않는다). `jq . ~/.claude/settings.json` 으로 문법 확인.
- [x] **Step 3: 실제 확인** — `npm run dev` 상태에서 Explore 서브에이전트를 하나 띄운다 → `tail -2 events/stream.jsonl` 에 `agent_start`/`agent_end` 와 `agentId` 가 있고, 화면에서 정약용이 불림→국궁 1번. `events/hook-errors.log` 가 없거나 비어 있다.

---

## Track B — 아트 (관문 1·2 통과 뒤)

**두 단계 구조.** 블렌더 스크립트(`render_parts.py`, `render_bow.py`)는 `art/blender/build/<name>/`(gitignore)에 파츠별 PNG 와 `meta.json`(캔버스·facing·피벗·파츠 목록·z·그룹·역할)만 쓴다. 시스템 `python3 art/blender/scripts/postprocess.py` 가 합성·검사·WebP·후광·rig JSON·`index.ts` 를 만든다. `$BL` = `setarch -R blender -b --factory-startup --python-exit-code 1`.

### Task 12: `rigkit` — 블렌더 밖 순수 파이썬 도우미

**Files:**
- Create: `art/blender/scripts/rigkit/__init__.py`, `art/blender/scripts/rigkit/core.py`, `art/blender/tests/conftest.py`(`../scripts` 를 `sys.path` 에 추가)
- Modify: `.gitignore` (`art/blender/build/`)
- Test: `art/blender/tests/test_rigkit.py`

**Interfaces:**
- Produces (`core.py`). `hex_to_linear` 과 `line_widths` 는 표준 라이브러리만 쓴다(블렌더 안에서도 import 하므로). 나머지는 Pillow·numpy 를 쓰고 블렌더에서 부르지 않는다:
  - `hex_to_linear(hex: str) -> tuple[float, float, float]` (sRGB → scene-linear, 표준 sRGB 전달 함수)
  - `line_widths(h_px: float) -> dict[str, float]` → `{"outer": 0.020*h, "inner": 0.012*h, "face": 0.016*h}`
  - `camera_view_to_canvas(v: tuple[float, float], canvas: tuple[int, int]) -> tuple[float, float]` → `(x*w, (1-y)*h)`
  - `compose(layers: list[Image]) -> Image` (낮은 z 부터 알파 합성)
  - `images_match(a: Image, b: Image) -> bool` (픽셀 완전 일치. 결정성은 `setarch -R` 로 보장하므로 허용 오차를 두지 않는다)
  - `alpha_bbox_height(img) -> int` · `touches_edge(img, margin: int = 1) -> bool`
  - `outline_width(img, row: int, side: "left" | "right", fill_hex: str) -> float` — 그 줄 바깥에서 안쪽으로, 채움색이 처음 나오기 직전까지 픽셀들의 `α/255` 합(Task 2 Step 3 과 같은 정의)
  - `color_share(img, hexes: list[str]) -> float` (불투명 픽셀 중 지정 색 오차 0 비율)
  - `make_halo(img, radius_px: int, color: str = "#efe4c8") -> Image`
  - `build_rig(name, facing, canvas, display, pivots, parts, bow) -> dict` (Task 9 `RigData` 와 키·형식 동일. `src` 는 `/characters/<name>/parts/<id>.webp`)
  - `write_index_ts(names: list[str], path: str) -> None` (Task 9 의 `index.ts` 형식, 이름 정렬)
  - `save_webp_lossless(img, path)` · `save_sheet(frames: list[Image], path, quality: int = 82) -> None` (가로 스트립, 폭 > 16383 이거나 quality 가 80~85 밖이면 `ValueError`)
  - `budget_bytes(char_dir: str) -> int`
  - `validate_rig(rig: dict) -> list[str]` (빈 목록 = 통과): 파츠 id 중복, z 중복, `prop` 그룹에 id 에 `sword` 가 든 파츠, 피벗 누락, `bow.frames * bow.frameW > 16383`

- [x] **Step 1: 실패 테스트** — 각 함수마다 최소 1개. 핵심 값:
```python
def test_hex_to_linear():
    assert hex_to_linear("#ffffff") == pytest.approx((1, 1, 1)); assert hex_to_linear("#808080")[0] == pytest.approx(0.2159, abs=1e-3)
def test_line_widths():
    assert line_widths(205) == pytest.approx({"outer": 4.1, "inner": 2.46, "face": 3.28})
def test_camera_view_to_canvas():
    assert camera_view_to_canvas((0.5, 0.75), (256, 256)) == (128.0, 64.0)
def test_outline_width_alpha_weighted():
    # 바깥부터 [투명, 먹 α72, 먹, 먹, 채움] → 72/255 + 1 + 1
    assert outline_width(row_img([None, ("#1d1611", 72), "#1d1611", "#1d1611", "#2c5f8d"]), 0, "left", "#2c5f8d") == pytest.approx(2.282, abs=1e-3)
def test_validate_rig_rejects_sword_in_prop():
    rig = sample_rig(); rig["parts"].append({"id": "sword", "src": "x", "z": 99, "group": "prop"})
    assert any("sword" in e for e in validate_rig(rig))
def test_save_sheet_limits(tmp_path):
    with pytest.raises(ValueError): save_sheet([Image.new("RGBA", (1400, 10))] * 12, tmp_path / "s.webp")
    with pytest.raises(ValueError): save_sheet([Image.new("RGBA", (10, 10))], tmp_path / "s.webp", quality=78)
def test_build_rig_matches_ts_shape():
    assert set(build_rig(**args)) == {"name","facing","canvas","display","pivots","parts","bow"}
```
- [x] **Step 2: 실패 확인** — Run: `python3 -m pytest art/blender/tests -q` / Expected: FAIL (모듈 없음)
- [x] **Step 3: 구현**
- [x] **Step 4: 통과 확인** — Run: `python3 -m pytest art/blender/tests -q` / Expected: PASS
- [x] **Step 5: 커밋** — `git add .gitignore art/blender && git commit -m "feat(devDogam): rigkit — 색 변환·합성·rig 데이터·검사 도우미"`

### Task 13: 공용 씬·머티리얼·먹선 + 씬 검사

**Files:**
- Create: `art/blender/scripts/scene_common.py`, `art/blender/scripts/build_managers.py`, `art/blender/scripts/characters/__init__.py`, `art/blender/tests/check_scene.py`

**Interfaces:**
- Produces (`scene_common.py`, bpy 사용, 첫머리 `sys.path` 처리):
  - `setup_render(scene, canvas=(256, 256)) -> None` — EEVEE, 해상도, `film_transparent`, Standard, `dither_intensity=0`, `use_stamp*` 전부 False, PNG RGBA 8bit
  - `setup_camera(scene, facing: str) -> bpy.types.Object` — 정사영, 3/4 고정. `facing` 별 고정 회전값 2개
  - `flat(name: str, hex: str) -> bpy.types.Material` — Emission 단색(`hex_to_linear`), 같은 이름이면 재사용
  - `setup_freestyle(scene, h_px: float) -> None` — `line_widths` 로 외곽(silhouette+border+external contour) / 안쪽(edge mark, alpha 0.8) 라인셋, 색 `hex_to_linear("#1d1611")`, 끝 ROUND, Calligraphy 없음. 두 라인셋 모두 `select_by_collection=True`, `collection=face_ink`, `collection_negation="EXCLUSIVE"`
  - `ink_curve(name, points, parent, h_px) -> bpy.types.Object` — 얼굴 선용 잉크 Emission 커브(bevel 폭 = `line_widths(h_px)["face"]` 를 월드 단위로 환산), 컬렉션 `face_ink` 에 링크
  - `register_part(obj, part_id: str, group: str, z: int, role: str | None = None)` — 커스텀 속성 `rig_part`·`rig_group`·`rig_z`·`rig_role`
  - `pivot_empty(name: str, group: str, location) -> bpy.types.Object` — 이름 `pivot.<group>`
  - `project_pivots(scene, camera, canvas) -> dict[str, list[float]]` — `bpy.context.view_layer.update()` 를 먼저 부르고 `empty.matrix_world.translation` 을 `world_to_camera_view` → `camera_view_to_canvas`
  - `set_bow_pose(t: float) -> None` — 등록된 국궁 피벗(허리)을 `22.5° × easeInOut(t)` 숙이고 공수 자세 팔 위치로 보간(인물 모듈이 공수 포즈를 등록)
- Produces (`build_managers.py`): `-- <out.blend> [--only <ManagerName>]` → `bpy.ops.wm.read_factory_settings(use_empty=True)` 로 빈 씬에서 시작해, 결정 표의 `MODULES` 로 `characters/<module>.py` 의 `build(collection)` 를 불러 인물별 컬렉션을 만들고 저장.

- [x] **Step 1: `check_scene.py` 먼저 작성(실패 검사)** — 열린 .blend 에 대해 단언: dither 0, stamp 전부 False, Standard, film_transparent, 모든 머티리얼이 Emission 단독 노드 트리(기본 `Material`·GP 머티리얼 없음), 라인셋 2개가 `face_ink` 를 제외, 파츠마다 `rig_part`·`rig_group`·`rig_z` 존재, 그룹마다 `pivot.<group>` 존재, z 중복 없음.
- [x] **Step 2: 실패 확인** — Run: `$BL -P art/blender/scripts/build_managers.py -- /tmp/claude-1000/s/336142930140/scratchpad/check.blend --only planner-dojeon && $BL /tmp/claude-1000/s/336142930140/scratchpad/check.blend -P art/blender/tests/check_scene.py` / Expected: 종료 코드 1 (`build_managers.py` 가 아직 없거나 검사 실패)
- [x] **Step 3: 구현** — `scene_common.py`, `build_managers.py`, 그리고 검사가 돌 수 있는 최소 `characters/dojeon.py`(관문 1 스파이크 수준 형태)
- [x] **Step 4: 통과 확인** — 같은 명령 / Expected: 종료 코드 0
- [x] **Step 5: 커밋** — `git add art/blender && git commit -m "feat(devDogam): 블렌더 공용 씬·단색 머티리얼·먹선 설정"`

### Task 14: 정도전 모델 + `render_parts.py` + `postprocess.py` → 앱에 첫 실제 rig

**Files:**
- Modify: `art/blender/scripts/characters/dojeon.py`
- Create: `art/blender/scripts/render_parts.py`, `art/blender/scripts/postprocess.py`, `art/blender/managers.blend`, `public/characters/planner-dojeon/parts/*.webp`, `src/data/rigs/planner-dojeon.json`
- Modify (생성): `src/data/rigs/index.ts`

**Interfaces:**
- Consumes: Task 12·13 전부, 관문 2 승인 시트
- Produces: `render_parts.py -- <managers.blend> --name <ManagerName> --out <dir>` (블렌더) — 파츠마다 다른 파츠 `hide_render=True` 로 단독 렌더한 PNG + `meta.json`.
- Produces: `postprocess.py parts --name <ManagerName> --build <dir> [--verify <dir2>] [--halo] [--preview <png>]` (python3) — `compose` 로 합성 미리보기 → `--verify` 면 두 빌드 폴더의 모든 PNG 가 `images_match` → 파츠 WebP 무손실 → `build_rig` → `validate_rig` 오류 있으면 종료 코드 1 → `src/data/rigs/<name>.json`·`index.ts` 기록. `--halo`(관문 1 이 (b))면 그룹별 `halo` 파츠(z 음수, `make_halo` 반경 캔버스 5px)를 추가.

- [x] **Step 1: 정도전 모델** — 파츠: `body`(단령 `#2C5F8D`, 흉배 없음), `head`, `hat`(사모, 날개가 머리와 엇갈리면 `hat_back`/`hat_front` 로 분리), `arm_back`, `arm_front`, `scroll`(두루마리, 그룹 `prop`), `eyes_open`, `eyes_closed`, `eyes_happy`, `brows`, `mouth`, `mouth_open`, `blush`. §5.2 모델링 규칙 1~4(관절 캡, 겹침 여유는 아래 레이어, 엇갈림은 앞뒤 분리). 공수 포즈 등록.
- [x] **Step 2: 렌더·검증** — Run: `$BL -P art/blender/scripts/build_managers.py -- art/blender/managers.blend && for d in a b; do $BL art/blender/managers.blend -P art/blender/scripts/render_parts.py -- --name planner-dojeon --out art/blender/build/planner-dojeon-$d; done && python3 art/blender/scripts/postprocess.py parts --name planner-dojeon --build art/blender/build/planner-dojeon-a --verify art/blender/build/planner-dojeon-b --preview /tmp/claude-1000/s/336142930140/scratchpad/dojeon-preview.png` (관문 1 이 (b)면 `--halo`) / Expected: 종료 코드 0, `validate_rig` 오류 0, 결정성 통과.
- [x] **Step 3: 화풍 수치 검사** — `postprocess.py` 가 미리보기에 대해 함께 출력·단언: `alpha_bbox_height` 가 캔버스 높이의 0.75~0.85, 몸통 중간 줄 `outline_width` 가 `line_widths(H)["outer"]` ±20%, `color_share(body, [단령, 깃, 먹선]) ≥ 0.9`, `touches_edge` False.
- [x] **Step 4: 앱 확인** — `npx vitest run && npm run build` 통과. dev 화면에서 정도전만 새 그림, 나머지는 폴백, 박스 크기 동일(말풍선·이름 위치 안 튐). `replay-events --scenario nested-delegation` 으로 불림·작업·카펫 이동 확인(시트는 Task 18 전이라 파츠 그대로).
- [x] **Step 5: 커밋** — `git add art/blender/scripts art/blender/managers.blend public/characters/planner-dojeon src/data/rigs && git commit -m "art(devDogam): 정도전 파츠 렌더와 rig 데이터"`

### Task 15: 장영실 모델

**Files:** Create `art/blender/scripts/characters/yeongsil.py`, 생성물 `public/characters/implementer-yeongsil/parts/*.webp`, `src/data/rigs/implementer-yeongsil.json`, `index.ts`, `managers.blend`

- [x] **Step 1: 모델** — 흉배 없는 단령 `#B8651E` + 사모(또는 두건, 관문 2 결정), 소품 `angbu`(앙부일구, 그룹 `prop`), `facing:"left"`. 정도전과 같은 얼굴 파츠 구성.
- [x] **Step 2: 렌더·검증** — Task 14 Step 2·3 명령에서 이름을 `implementer-yeongsil` 로 / Expected: 같은 기준 통과.
- [x] **Step 3: 커밋** — 해당 파일만 add 후 `git commit -m "art(devDogam): 장영실 파츠 렌더"`

### Task 16: 이순신 모델 (갑주 그림 색 + 반려 파츠)

**Files:** Create `art/blender/scripts/characters/sunsin.py`, 생성물 `public/characters/reviewer-sunsin/parts/*.webp`, `src/data/rigs/reviewer-sunsin.json`, `index.ts`, `managers.blend`

- [x] **Step 1: 모델** — 두정갑+투구, 관문 2 의 그림 색(먹선 대비 ≥2.5:1), 판 테두리·징 금속색, 적색 술, 볼터치 없음 또는 ≤30%. 칼은 칼집에 꽂힌 채 `sword_back`/`sword_front` 로 나눠 그룹 `body`. 반려 파츠 `reject_scroll`(role `scroll`, 그룹 `prop`), `seal`(role `seal`, 朱 `#b5302a` 손잡이, 그룹 `armFront`), `seal_mark`(role `seal-mark`, 朱 인영, 그룹 `prop`). 눈썹 기본값이 결연.
- [x] **Step 2: 렌더·검증** — Task 14 Step 2·3 명령에서 이름을 `reviewer-sunsin` 으로. `color_share` 기대 색은 관문 2 갑주 색 + 먹선 + 금속색. `validate_rig` 가 `prop` 그룹에 `sword` 없음을 통과.
- [x] **Step 3: 앱 확인** — "반려(모의)" 버튼 → 두루마리 등장·도장 1회·인영 남김, 1.6초 뒤 idle. 흔들림·반동 과장 없음. reduced-motion 에서는 인영이 즉시 보인다.
- [x] **Step 4: 커밋** — `git commit -m "art(devDogam): 이순신 파츠 렌더와 반려 도장"`

### Task 17: 정약용 모델

**Files:** Create `art/blender/scripts/characters/yagyong.py`, 생성물 `public/characters/ideator-yagyong/parts/*.webp`, `src/data/rigs/ideator-yagyong.json`, `index.ts`, `managers.blend`

- [x] **Step 1: 모델** — 사모+단령 `#7BA05B`+학 흉배, 소품 `book`·`brush`(그룹 `prop`), `facing:"right"`.
- [x] **Step 2: 렌더·검증** — Task 14 Step 2·3 명령에서 이름을 `ideator-yagyong` 으로.
- [x] **Step 3: 커밋** — `git commit -m "art(devDogam): 정약용 파츠 렌더"`

### Task 18: 국궁 시트 (파츠별 렌더 → 프레임 합성)

**Files:**
- Create: `art/blender/scripts/render_bow.py`, 생성물 `public/characters/<name>/bow.webp` ×4
- Modify: `art/blender/scripts/postprocess.py` (`bow` 하위 명령), 생성 `src/data/rigs/<name>.json` 의 `bow`
- Test: `art/blender/tests/test_rigkit.py`

**Interfaces:**
- Consumes: `set_bow_pose`, `compose`, `images_match`, `save_sheet`, `build_rig`
- Produces: `render_bow.py -- --name <ManagerName> --out <dir>` (블렌더) — 포즈 t = k/12 (k = 0..12)마다 파츠별 단독 렌더 PNG(`<dir>/k<kk>/<part>.png`).
- Produces: `postprocess.py bow --name <ManagerName> --build <dir> --parts-build <render_parts 빌드 폴더>` (python3) — 프레임마다 rig 의 z 순서로 합성. **k=0 합성본이 대기 합성본과 `images_match` 가 아니면 종료 코드 1.** k=1..12 의 12프레임을 `save_sheet(quality=82)` 로 저장하고 rig JSON 의 `bow` 를 `{src, frames:12, frameW:256, frameH:256}` 로 갱신. 모든 프레임 `touches_edge` False(캔버스 여백 확인).

- [x] **Step 1: 실패 테스트** — `test_rigkit.py` 에 `sheet_frame(sheet, i, fw) -> Image` 테스트 추가(12프레임 시트에서 i번째 잘라내기가 원본 프레임과 같은 크기·위치).
- [x] **Step 2: 실패 확인 → 구현 → 통과** — Run: `python3 -m pytest art/blender/tests -q` / Expected: PASS
- [x] **Step 3: 4명 렌더** — Run: 이름마다 `$BL art/blender/managers.blend -P art/blender/scripts/render_bow.py -- --name <name> --out art/blender/build/<name>-bow && python3 art/blender/scripts/postprocess.py bow --name <name> --build art/blender/build/<name>-bow --parts-build art/blender/build/<name>-a` / Expected: 종료 코드 0 ×4
- [x] **Step 4: 용량** — Run: `PYTHONPATH=art/blender/scripts python3 -c "from rigkit.core import budget_bytes as b; [print(n, b(f'public/characters/{n}')) for n in ['planner-dojeon','implementer-yeongsil','reviewer-sunsin','ideator-yagyong']]"` / Expected: 모두 ≤ 307200 바이트, 시트가 85~90% 안팎. 넘으면 q 를 80 까지만 내리고, 그래도 넘으면 파츠를 알파 bbox 로 크롭하거나 아틀라스로 묶는다(§6 재량). 그래도 안 되면 사용자에게 묻는다.
- [x] **Step 5: 앱 확인** — `replay-events --scenario all-four-end` → 4명이 차례로 카펫에서 시트 국궁(20~25°, 최저점 멈춤·말풍선, 뒷걸음 복귀). `same-manager-consecutive` → 이순신 국궁 2번이 모두 보인다. 파츠↔시트 전환 순간 튐 없음(0.25배속 화면 녹화로 확인).
- [x] **Step 6: 커밋** — `git commit -m "art(devDogam): 매니저 4인 국궁 시트"`

---

## Track C — 마무리

### Task 19: 성능 합격선·화면 크기·문서

**Files:**
- Create: `scripts/perf-final.json`
- Modify: `prd.md` (§4.6·§8.1·§8.3 의 매니저 관련 문장), `docs/superpowers/specs/2026-12-13-manager-character-rig-design.md` (상태 줄)

- [x] **Step 1: 성능** — Run: `npm run build && npm run start`(백그라운드) 후 `node scripts/perf-idle.mjs http://localhost:3000 --runs 3 > scripts/perf-final.json` / Expected: `taskMs` ≤ 기준선 `taskMs`, `rafs` ≤ 기준선(목표 0), `paints` ≤ 기준선, `layouts` 0.
  - 판정 메모(ruling): "`layouts` 0" 은 headless 측정 하한 1(빈 정적 페이지도 1)로 해석했다 — 하한 1 이하면 통과.
- [x] **Step 2: 화면 크기** — 1280×800, 1366×768 에서 4명 대기·국궁 스크린샷. 겹침 없음, 이름 라벨·말풍선 잘림 없음.
- [x] **Step 3: reduced motion** — 개발자도구에서 `prefers-reduced-motion: reduce` 에뮬레이션 → 숨쉬기·깜빡임·카펫 이동 없음, 상태 전환은 즉시 반영.
- [x] **Step 4: 문서** — `prd.md` 해당 절을 §5.7 표대로 고친다(2~2.5등신·작은 뜬 눈, 숨쉬기+깜빡임, 얼굴 채널+국궁 최저점 말풍선, 朱 도장 유지, 상시 루프는 3초 상한 예외, 배경은 관문 1 결정). 스펙 상태 줄을 "구현 완료(2026-xx-xx)"로.
- [x] **Step 5: 커밋** — `git add scripts/perf-*.json prd.md docs && git commit -m "docs(devDogam): 성능 결과와 PRD 매니저 절 갱신"`

### Task 20: 독립 검수와 마무리

- [ ] **Step 1: 검수** — 구현과 분리된 `reviewer-sunsin` 에이전트(또는 `/code-review`)에 브랜치 전체 diff 와 스펙·이 계획을 주고 검수. 지적은 superpowers:receiving-code-review 방식으로 확인한 뒤 고친다.
- [ ] **Step 2: 최종 확인** — Run: `npx vitest run && python3 -m pytest art/blender/tests -q && npx tsc --noEmit && npm run lint && npm run build` / Expected: 전부 통과.
- [ ] **Step 3: 푸시 여부를 사용자에게 묻는다** (`feat/character-rig`). 승인 전에는 푸시하지 않는다.

---

## 부록. 계획 검증 반영 기록 (2026-12-13)

4개 관점(스펙 대응·실행 가능성, 상태 기계, 웹 런타임·테스트 환경, 블렌더 파이프라인·훅)에서 검토하고, 관점마다 독립 에이전트가 반박 검증했다. 지적 46건 가운데 확인 45건, 판단 보류 1건(성능 기준선 절대값 — Task 1 Expected 를 상대 비교로 완화)이다. 주요 반영:
- 블렌더 결정성: `setarch -R` 없이는 Freestyle 파츠 렌더 픽셀이 프로세스마다 다름(재현) → 모든 블렌더 명령에 적용.
- 블렌더 내장 파이썬에 Pillow 없음(재현) → 렌더(블렌더)와 후처리(python3) 두 단계로 분리, `sys.path` 처리.
- 얼굴 커브에 외곽 라인셋이 붙어 선이 두꺼워짐(재현) → `face_ink` 컬렉션 제외. sRGB→linear 변환, 피벗 투영 전 `view_layer.update()`.
- 측정 정의 확정: 선 굵기(α 가중 폭), 색 비율(≥90%), ±8° 구멍 정의.
- 상태 기계: `animate` 의미를 1회성 전이로 한정(첫 화면 루프 정지 결함), 같은 매니저 연속 국궁을 `since`/`key` 로 재생, 30분 상한을 `nextDeadline` 에 포함, 숨김 처리 보강, 대기 중 working→idle, `king` 무시, Task 6 테스트를 `isBowRequested` 로.
- 타입·도구: `AgentEvent.agentId`, `Scenario` 타입, JSON 단언, tsc·eslint 범위에서 복사본 폴더 제외.
- 화면: 이름 라벨을 박스 밖으로 빼 래퍼 높이 고정(실제 DOM 기준 겹침 결함), 국궁 최저점 말풍선, 배경 (a) 선택 시 작업, CSS 애니메이션 합치기·전 그룹 숨쉬기·애니 없을 때 최종 상태.
- 기타: 훅 기본 경로 테스트를 임시 복사본으로, 재생 단계 `at` 정렬, 시트 q ≥ 80, 서버 경로, 모듈 이름 매핑, conftest.
