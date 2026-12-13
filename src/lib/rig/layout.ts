// ── 매니저 배치·카펫 위치·겹침 순서 (계획 "이 계획이 정한 값" 표, 스펙 §5.4) ──────

import type { BodyState, ManagerName } from "./types";

/** left·top 은 어전 섹션 크기에 대한 0~1 비율. 래퍼 발끝(translate(-50%,-100%))이 이 점에 붙는다 */
export interface Slot { name: ManagerName; side: "left" | "right"; left: number; top: number }

export const MANAGER_SLOTS: readonly Slot[] = [
  { name: "planner-dojeon", side: "left", left: 0.35, top: 0.7 },
  { name: "ideator-yagyong", side: "left", left: 0.15, top: 0.88 },
  { name: "implementer-yeongsil", side: "right", left: 0.85, top: 0.88 },
  { name: "reviewer-sunsin", side: "right", left: 0.65, top: 0.7 },
];

/** 매니저 이름 라벨 높이(박스 아래 absolute) */
export const LABEL_H = 24;
/** 임금 이름 라벨 높이(KingCharacter 열 안: text-sm 20px + mt-4 16px) */
export const KING_LABEL_H = 36;

/** 임금 발끝 y 비율(page.tsx 임금 래퍼 top 45%) */
const KING_FEET = 0.45;

/**
 * 국궁 때 서는 곳까지의 이동량(px). 서는 곳 = 카펫 중앙선(x = 0.5W),
 * 발끝 y = 0.45H + 1.1×box.h(임금 발끝 아래).
 */
export function carpetTarget(
  slot: Slot,
  box: { w: number; h: number },
  section: { w: number; h: number },
): { dx: number; dy: number } {
  return {
    dx: 0.5 * section.w - slot.left * section.w,
    dy: KING_FEET * section.h + 1.1 * box.h - slot.top * section.h,
  };
}

/** 뒷줄(top 70%) 10, 앞줄(top 88%) 12, 국궁 중 25. 임금은 20 그대로 */
export function managerZ(slot: Slot, body: BodyState): number {
  if (body === "report") return 25;
  return slot.top >= 0.8 ? 12 : 10;
}
