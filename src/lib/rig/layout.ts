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
  return isFrontRow(slot) ? 12 : 10;
}

// ── 도제 클러스터 (Task 10b) ──────────────────────────────────────────────────
// 뒷줄은 이름 라벨 바로 아래에 부채꼴로, 앞줄은 아래 공간이 모자라므로(top 88%) 박스 옆
// 화면 중앙 쪽에 발끝선을 맞춰 한 줄로 둔다. 좌표는 발끝(래퍼 아래 가운데) 기준 px.

/** 도제 한 명의 자리(아바타 40 + 라벨 폭 여유) */
export const DOJE_W = 56;
/** 도제 한 명의 높이(아바타 40 + gap 4 + 라벨 줄, 실측 67px) */
export const DOJE_H = 68;
/** 앞줄 옆 배치 간격 */
const DOJE_STEP = 56;
/** 박스 옆 배치 때 박스와의 틈 */
const DOJE_SIDE_GAP = 4;

/** 뒷줄 부채꼴 X 오프셋 — n명 균등 배치 */
function fanOffsets(count: number): number[] {
  if (count === 0) return [];
  if (count === 1) return [0];
  if (count === 2) return [-36, 36];
  if (count === 3) return [-48, 0, 48];
  const span = 96;
  const step = span / (count - 1);
  return Array.from({ length: count }, (_, i) => -span / 2 + step * i);
}

export function isFrontRow(slot: Slot): boolean {
  return slot.top >= 0.8;
}

/** 도제 i 의 가운데 x 와 위쪽 y (발끝 기준 px) */
export function dojeCluster(slot: Slot, count: number, box: { w: number; h: number }): { cx: number; top: number }[] {
  if (isFrontRow(slot)) {
    const dir = slot.side === "left" ? 1 : -1; // 화면 중앙 쪽
    return Array.from({ length: count }, (_, i) => ({
      cx: dir * (box.w / 2 + DOJE_SIDE_GAP + DOJE_W / 2 + i * DOJE_STEP),
      top: -DOJE_H,
    }));
  }
  return fanOffsets(count).map((cx) => ({ cx, top: LABEL_H - 8 }));
}

// ── 국궁 멈춤 말풍선 (Task 10b) ───────────────────────────────────────────────
// 국궁 자리는 임금 바로 아래(중앙선)라 머리 위 말풍선은 임금을 가린다. report 중에는
// 박스 옆, 임금 열 반대쪽(left 매니저 → 왼쪽, right → 오른쪽)에 박스 위쪽 모서리 높이로 둔다.

export const REPORT_BUBBLE = {
  /** 박스와의 가로 틈 */
  gap: 8,
  /** 말풍선 최대 폭(ChatBubble 텍스트 140 + 여백은 넘지 않게 nowrap·ellipsis) */
  w: 140,
  /** 말풍선 높이(text-xs 1줄 + py-2 + border) */
  h: 36,
  /** 말풍선 바닥이 박스 윗변보다 내려오는 양 */
  drop: 8,
} as const;

/** report 말풍선 사각형(발끝 기준 px) */
export function reportBubbleRect(slot: Slot, box: { w: number; h: number }): { x0: number; x1: number; y0: number; y1: number } {
  const y1 = -box.h + REPORT_BUBBLE.drop;
  const y0 = y1 - REPORT_BUBBLE.h;
  if (slot.side === "left") {
    const x1 = -box.w / 2 - REPORT_BUBBLE.gap;
    return { x0: x1 - REPORT_BUBBLE.w, x1, y0, y1 };
  }
  const x0 = box.w / 2 + REPORT_BUBBLE.gap;
  return { x0, x1: x0 + REPORT_BUBBLE.w, y0, y1 };
}
