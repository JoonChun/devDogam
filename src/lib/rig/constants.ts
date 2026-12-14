// ── 매니저 리그 상수 (계획 "이 계획이 정한 값" 표, 스펙 §5.3) ─────────────────

import type { ManagerName } from "./types";

export const SUMMON_MS = 400;
export const CARPET_IN_MS = 500;
export const BOW_DOWN_MS = 600;
export const BOW_HOLD_MS = 400;
export const BOW_UP_MS = 400;
export const CARPET_OUT_MS = 500;
/** 국궁 전체 길이 = 카펫 진입 + 내려가기 + 멈춤 + 올라오기 + 카펫 퇴장 */
export const REPORT_MS = CARPET_IN_MS + BOW_DOWN_MS + BOW_HOLD_MS + BOW_UP_MS + CARPET_OUT_MS; // 2400
export const DONE_MS = 600;
/** 두루마리 등장 0.4 + 도장 0.4 + 유지 0.8 */
export const REJECT_MS = 1600;
export const STALE_BOW_MS = 10_000;
export const ACTIVE_SAFETY_CAP_MS = 1_800_000;

/** 최근 이벤트 id 보관 개수 (중복 이벤트 거르기) */
export const SEEN_IDS_CAP = 500;

/** 깜빡임 주기(초). 감긴 구간 = 주기의 2.5% */
export const BLINK_PERIOD_S: Record<ManagerName, number> = {
  "planner-dojeon": 4.3,
  "implementer-yeongsil": 5.1,
  "reviewer-sunsin": 3.7,
  "ideator-yagyong": 5.9,
};

/** 국궁 시트 프레임 수(포즈 1..12; 포즈 0 은 대기 파츠). RiggedCharacter.module.css 의 steps(11)·-11 과
 *  art/blender/scripts/postprocess.py BOW_FRAMES·rigkit.validate_rig 가 이 값에 묶여 있다 */
export const BOW_FRAMES = 12;

/** 매니저 표시 박스(CSS px) */
export const DISPLAY_BOX = { w: 128, h: 128 } as const;
