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

/** 국궁 박스와 단상 막대 사이 틈 */
const BOW_DAIS_GAP = 2;

/**
 * 국궁 자리 발끝 y(섹션 px) = 0.45H + 1.1×box.h(임금 발끝 아래). 세로로 긴 섹션(가로세로비 < 약 1.8)에서는
 * 배경 단상 막대가 그보다 아래로 내려오므로, 박스 윗변이 단상 아래에 오도록 그만큼 내린다.
 */
export function bowFeetY(box: { w: number; h: number }, section: { w: number; h: number }): number {
  return Math.max(KING_FEET * section.h + 1.1 * box.h, kingDaisRect(section).y1 + BOW_DAIS_GAP + box.h);
}

/**
 * 국궁 때 서는 곳까지의 이동량(px). 서는 곳 = 카펫 중앙선(x = 0.5W), 발끝 y = bowFeetY.
 */
export function carpetTarget(
  slot: Slot,
  box: { w: number; h: number },
  section: { w: number; h: number },
): { dx: number; dy: number } {
  return {
    dx: 0.5 * section.w - slot.left * section.w,
    dy: bowFeetY(box, section) - slot.top * section.h,
  };
}

/** 뒷줄(top 70%) 10, 앞줄(top 88%) 12, 국궁 중 25. 임금은 20 그대로 */
export function managerZ(slot: Slot, body: BodyState): number {
  if (body === "report") return 25;
  return isFrontRow(slot) ? 12 : 10;
}

// ── 도제 클러스터 (Task 10b) ──────────────────────────────────────────────────
// 좌표는 발끝(래퍼 아래 가운데) 기준 px.
// - 뒷줄(top 70%): 이름 라벨 아래 한 줄. 화면 중앙 쪽으로 BACK_ROW_SHIFT 만큼 밀어 앞줄 옆 열과
//   떨어뜨린다(국궁 자리는 라벨 위쪽 높이라 y 로 겹치지 않는다).
// - 앞줄(top 88%): 아래 공간이 모자라 박스 옆에 바닥을 발끝선에 맞춘 열로 쌓는다.
//   0·1번은 화면 중앙 쪽 열(아래→위), 2·3번은 화면 가장자리 쪽 열(아래→위).

/** 도제 한 명의 폭 — 가장 긴 라벨 "도화서 화원" text-xs 실측 61.7px + 라벨 알약 좌우 패딩 8 + 여유 */
export const DOJE_W = 74;
/** 도제 한 명의 높이(아바타 40 + gap 4 + 라벨 줄, 실측 67px) */
export const DOJE_H = 68;
/** 박스 옆 배치 때 박스와의 틈 */
const DOJE_SIDE_GAP = 4;
/** 뒷줄 클러스터를 화면 중앙 쪽으로 미는 양 */
const BACK_ROW_SHIFT = 24;
/** 뒷줄 클러스터 위쪽 = 라벨 아래 + 틈 */
const BACK_ROW_GAP = 2;
/** 뒷줄 클러스터와 국궁 박스 사이 가로 틈 */
const BACK_ROW_BOW_GAP = 2;

// ── 좁은 화면: 캐릭터 층 축소 ─────────────────────────────────────────────────
// 박스·도제·라벨은 px 고정이라 섹션 폭이 좁으면 클러스터끼리 겹치고 가장자리 열이 잘린다.
// 섹션 폭이 STAGE_MIN_W 보다 좁으면 캐릭터 층(임금·매니저·도제·말풍선)을 설계 폭 STAGE_MIN_W,
// 같은 가로세로비의 설계 높이로 배치하고 scale(실제 폭/설계 폭)으로 줄인다. 넓으면 그대로(scale 1).

/** 겹침·잘림 없이 배치되는 최소 설계 폭(px) */
export const STAGE_MIN_W = 1152;

/** 캐릭터 층의 설계 크기와 축소 비율 */
export function stageOf(section: { w: number; h: number }): { w: number; h: number; scale: number } {
  if (section.w >= STAGE_MIN_W) return { w: section.w, h: section.h, scale: 1 };
  const scale = section.w / STAGE_MIN_W;
  return { w: STAGE_MIN_W, h: section.h / scale, scale };
}

export function isFrontRow(slot: Slot): boolean {
  return slot.top >= 0.8;
}

/**
 * 도제 i 의 가운데 x 와 위쪽 y (발끝 기준 px).
 * 뒷줄: 섹션이 낮아(1280×521 등) 국궁 박스 아래쪽이 클러스터 높이까지 내려오면, 클러스터의 중앙 쪽 끝이
 * 국궁 박스(카펫 중앙선 ± box.w/2)를 넘지 않게 BACK_ROW_SHIFT 를 줄인다(넉넉한 높이에서는 그대로).
 */
export function dojeCluster(
  slot: Slot,
  count: number,
  box: { w: number; h: number },
  section: { w: number; h: number },
): { cx: number; top: number }[] {
  const inward = slot.side === "left" ? 1 : -1; // 화면 중앙 쪽
  if (isFrontRow(slot)) {
    const side = box.w / 2 + DOJE_SIDE_GAP + DOJE_W / 2;
    return Array.from({ length: count }, (_, i) => ({
      cx: (i < 2 ? inward : -inward) * side,
      top: -DOJE_H * (1 + (i % 2)),
    }));
  }
  const top = LABEL_H + BACK_ROW_GAP;
  let shift = BACK_ROW_SHIFT;
  const bowBottom = bowFeetY(box, section) + LABEL_H - slot.top * section.h; // 발끝 기준
  if (count > 0 && bowBottom > top) {
    // 중앙 쪽 끝(발끝 기준) ≤ 국궁 박스 가장자리 - 틈 이 되도록 (inward 방향 거리로 계산)
    const room = Math.abs(0.5 * section.w - slot.left * section.w) - box.w / 2 - BACK_ROW_BOW_GAP;
    shift = Math.min(shift, room - (count * DOJE_W) / 2);
  }
  const start = (-(count - 1) * DOJE_W) / 2 + inward * shift;
  return Array.from({ length: count }, (_, i) => ({ cx: start + i * DOJE_W, top }));
}

// ── 임금 단상 막대 (배경 SVG 의 옥좌 단상, Task 10b) ────────────────────────────
// IlwolObongdo 는 viewBox 1000×600 을 preserveAspectRatio="xMidYMid slice" 로 그린다.
// 단상(황금 테두리 포함) = SVG x 418~582, y 240~282.

const SVG_VIEW = { w: 1000, h: 600 } as const;
const DAIS_SVG = { x0: 418, x1: 582, y0: 240, y1: 282 } as const;

/** 단상 막대의 섹션 좌표 사각형(px) */
export function kingDaisRect(section: { w: number; h: number }): { x0: number; x1: number; y0: number; y1: number } {
  const s = Math.max(section.w / SVG_VIEW.w, section.h / SVG_VIEW.h);
  const ox = (section.w - SVG_VIEW.w * s) / 2;
  const oy = (section.h - SVG_VIEW.h * s) / 2;
  return { x0: ox + DAIS_SVG.x0 * s, x1: ox + DAIS_SVG.x1 * s, y0: oy + DAIS_SVG.y0 * s, y1: oy + DAIS_SVG.y1 * s };
}

// ── 국궁 멈춤 말풍선 (Task 10b) ───────────────────────────────────────────────
// 국궁 자리는 임금 바로 아래(중앙선)라 머리 위 말풍선은 임금을 가린다. report 중에는
// 임금 열 반대쪽(left 매니저 → 왼쪽, right → 오른쪽)에 둔다. 가로로는 박스와 단상 막대를
// 모두 비키고, 세로로는 바닥이 박스 윗변 +drop 이되 뒷줄 매니저 머리보다 위에 둔다.

export const REPORT_BUBBLE = {
  /** 박스·단상과의 가로 틈 */
  gap: 8,
  /** 말풍선 최대 폭(ChatBubble 텍스트 최대 140 + px-3 24 + 테두리 4) */
  w: 168,
  /** 말풍선 높이(text-xs 1줄 + py-2 + border, 실측 36) */
  h: 36,
  /** 말풍선 바닥이 박스 윗변보다 내려오는 양(뒷줄 머리에 막히면 덜 내려온다) */
  drop: 8,
} as const;

/** 뒷줄 매니저 박스 윗변 y 비율 기준 top */
const BACK_ROW_TOP = 0.7;

/** report 말풍선 사각형(국궁 자리 발끝 기준 px) */
export function reportBubbleRect(
  slot: Slot,
  box: { w: number; h: number },
  section: { w: number; h: number },
): { x0: number; x1: number; y0: number; y1: number } {
  const feetX = 0.5 * section.w;
  const feetY = bowFeetY(box, section);
  const dais = kingDaisRect(section);
  const backTop = BACK_ROW_TOP * section.h - box.h;
  const y1 = Math.min(feetY - box.h + REPORT_BUBBLE.drop, backTop - 2) - feetY;
  const y0 = y1 - REPORT_BUBBLE.h;
  if (slot.side === "left") {
    const x1 = Math.min(feetX - box.w / 2, dais.x0) - REPORT_BUBBLE.gap - feetX;
    return { x0: x1 - REPORT_BUBBLE.w, x1, y0, y1 };
  }
  const x0 = Math.max(feetX + box.w / 2, dais.x1) + REPORT_BUBBLE.gap - feetX;
  return { x0, x1: x0 + REPORT_BUBBLE.w, y0, y1 };
}

// ── 제자리 말풍선과 국궁 말풍선의 충돌 (Task 19) ─────────────────────────────────
// 제자리 말풍선(머리 위, ManagerCharacter)은 마지막 메시지를 계속 보여 준다. 국궁 말풍선은
// 뒷줄 머리 바로 위 높이라, 같은 쪽 뒷줄 매니저의 제자리 말풍선과 같은 자리에 온다
// (1280×800 실측: 장영실 국궁 말풍선 x 753~881 ↔ 이순신 말풍선 x 768~897, y 같은 줄).
// 국궁 2.4s 동안 겹치는 제자리 말풍선만 잠시 숨긴다(스크린리더 aria-live 는 그대로).

/** 제자리 말풍선: 박스 위 8px, 최대 폭 140(page/ManagerCharacter), 꼬리 여유 8 */
const REST_BUBBLE = { gap: 8, w: 140, tail: 8 } as const;

/** 제자리 말풍선 사각형(섹션 px) */
export function restBubbleRect(
  slot: Slot,
  box: { w: number; h: number },
  section: { w: number; h: number },
): { x0: number; x1: number; y0: number; y1: number } {
  const cx = slot.left * section.w;
  const y1 = slot.top * section.h - box.h - REST_BUBBLE.gap;
  const half = REST_BUBBLE.w / 2 + REST_BUBBLE.tail;
  return { x0: cx - half, x1: cx + half, y0: y1 - REPORT_BUBBLE.h, y1 };
}

/** reporter 가 국궁 중일 때 slot 의 제자리 말풍선이 국궁 말풍선과 겹쳐 숨겨야 하는가 */
export function restBubbleBlocked(
  slot: Slot,
  reporter: Slot | undefined,
  box: { w: number; h: number },
  section: { w: number; h: number },
): boolean {
  if (!reporter || reporter.name === slot.name) return false;
  const fx = 0.5 * section.w;
  const fy = bowFeetY(box, section);
  const b = reportBubbleRect(reporter, box, section);
  const r = restBubbleRect(slot, box, section);
  return fx + b.x0 < r.x1 && r.x0 < fx + b.x1 && fy + b.y0 < r.y1 && r.y0 < fy + b.y1;
}

// ── 이름 라벨 알약 (Task 10b) ─────────────────────────────────────────────────
// 국궁 중 라벨이 붉은 카펫(#8B0000) 위에 오므로 반투명 한지 바탕을 깐다(먹 글씨 대비 ≥ 4.5).

export const LABEL_PILL = { rgb: [239, 228, 200] as const, alpha: 0.85 };
export const LABEL_PILL_BG = `rgba(${LABEL_PILL.rgb.join(", ")}, ${LABEL_PILL.alpha})`;
