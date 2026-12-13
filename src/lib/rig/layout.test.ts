import { describe, expect, it } from "vitest";
import {
  DOJE_H, DOJE_W, KING_LABEL_H, LABEL_H, MANAGER_SLOTS, REPORT_BUBBLE,
  carpetTarget, dojeCluster, managerZ, reportBubbleRect, type Slot,
} from "./layout";

interface Rect { x0: number; x1: number; y0: number; y1: number }
const overlaps = (a: Rect, b: Rect) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

const box = { w: 128, h: 128 };
const slot = (name: Slot["name"]) => MANAGER_SLOTS.find((s) => s.name === name)!;

describe("MANAGER_SLOTS", () => {
  it("기존 MANAGER_LAYOUT 좌표 그대로", () => {
    expect(MANAGER_SLOTS.map((s) => [s.name, s.side, s.left, s.top])).toEqual([
      ["planner-dojeon", "left", 0.35, 0.7],
      ["ideator-yagyong", "left", 0.15, 0.88],
      ["implementer-yeongsil", "right", 0.85, 0.88],
      ["reviewer-sunsin", "right", 0.65, 0.7],
    ]);
  });
});

describe("carpetTarget", () => {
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
        for (const o of MANAGER_SLOTS.filter((o) => o.name !== s.name)) {
          const ox = o.left * section.w, oy = o.top * section.h;
          expect(overlaps(bower, { x0: ox - box.w / 2, x1: ox + box.w / 2, y0: oy - box.h, y1: oy + LABEL_H })).toBe(false);
        }
        expect(bower.x0 >= 0 && bower.x1 <= section.w && bower.y1 <= section.h).toBe(true);
      }
    });
  }

  it("서는 곳은 카펫 중앙선(x=0.5W), 발끝 y=0.45H+1.1×box.h", () => {
    const section = { w: 1280, h: 640 };
    for (const s of MANAGER_SLOTS) {
      const { dx, dy } = carpetTarget(s, box, section);
      expect(s.left * section.w + dx).toBeCloseTo(640);
      expect(s.top * section.h + dy).toBeCloseTo(0.45 * 640 + 1.1 * 128);
    }
  });

  it("섹션 폭이 2배면 dx 도 2배(중앙선까지 거리에 비례)", () => {
    for (const s of MANAGER_SLOTS) {
      const a = carpetTarget(s, box, { w: 1280, h: 640 });
      const b = carpetTarget(s, box, { w: 2560, h: 640 });
      expect(b.dx).toBeCloseTo(2 * a.dx);
      expect(b.dy).toBeCloseTo(a.dy);
    }
  });

  it("left 매니저는 dx>0, right 매니저는 dx<0", () => {
    for (const s of MANAGER_SLOTS) {
      const { dx } = carpetTarget(s, box, { w: 1280, h: 640 });
      if (s.side === "left") expect(dx).toBeGreaterThan(0);
      else expect(dx).toBeLessThan(0);
    }
  });
});

describe("managerZ", () => {
  it("report 25 > 임금 20 > 앞줄 12 > 뒷줄 10", () => {
    const KING_Z = 20;
    const back = slot("planner-dojeon"), front = slot("ideator-yagyong");
    expect(managerZ(back, "idle")).toBe(10);
    expect(managerZ(slot("reviewer-sunsin"), "working")).toBe(10);
    expect(managerZ(front, "idle")).toBe(12);
    expect(managerZ(slot("implementer-yeongsil"), "done")).toBe(12);
    expect(managerZ(back, "report")).toBe(25);
    expect(managerZ(front, "report")).toBe(25);
    expect(managerZ(back, "report")).toBeGreaterThan(KING_Z);
    expect(KING_Z).toBeGreaterThan(managerZ(front, "idle"));
    expect(managerZ(front, "idle")).toBeGreaterThan(managerZ(back, "idle"));
  });
});

// ── Task 10b: 도제 클러스터·국궁 말풍선 위치 ──────────────────────────────────
const SECTIONS = [{ w: 1280, h: 640 }, { w: 1280, h: 632 }, { w: 1366, h: 600 }];
const managerRect = (o: Slot, section: { w: number; h: number }): Rect => {
  const ox = o.left * section.w, oy = o.top * section.h;
  return { x0: ox - box.w / 2, x1: ox + box.w / 2, y0: oy - box.h, y1: oy + LABEL_H };
};
const kingRect = (section: { w: number; h: number }): Rect => ({
  x0: section.w / 2 - 40, x1: section.w / 2 + 40, y0: 0.45 * section.h - 80 - KING_LABEL_H, y1: 0.45 * section.h,
});
const bowerRect = (s: Slot, section: { w: number; h: number }): Rect => {
  const { dx, dy } = carpetTarget(s, box, section);
  const fx = s.left * section.w + dx, fy = s.top * section.h + dy;
  return { x0: fx - box.w / 2, x1: fx + box.w / 2, y0: fy - box.h, y1: fy + LABEL_H };
};
/** 도제 i 의 섹션 좌표 사각형(발끝 기준 오프셋을 더함) */
const dojeRects = (s: Slot, count: number, section: { w: number; h: number }): Rect[] => {
  const fx = s.left * section.w, fy = s.top * section.h;
  return dojeCluster(s, count, box).map((d) => ({
    x0: fx + d.cx - DOJE_W / 2, x1: fx + d.cx + DOJE_W / 2, y0: fy + d.top, y1: fy + d.top + DOJE_H,
  }));
};

describe("dojeCluster", () => {
  it("앞줄은 박스 옆(화면 중앙 쪽), 뒷줄은 이름 라벨 아래", () => {
    const front = dojeCluster(slot("ideator-yagyong"), 2, box);
    expect(front.every((d) => d.top + DOJE_H === 0)).toBe(true); // 발끝선에 바닥을 맞춘다
    expect(front.every((d) => d.cx - DOJE_W / 2 >= box.w / 2)).toBe(true); // left 매니저 → 오른쪽 옆
    const frontR = dojeCluster(slot("implementer-yeongsil"), 2, box);
    expect(frontR.every((d) => d.cx + DOJE_W / 2 <= -box.w / 2)).toBe(true); // right 매니저 → 왼쪽 옆
    const back = dojeCluster(slot("planner-dojeon"), 3, box);
    expect(back.every((d) => d.top >= LABEL_H - 8)).toBe(true);
    expect(back.map((d) => d.cx)).toEqual([-48, 0, 48]);
  });

  for (const section of SECTIONS) {
    it(`${section.w}×${section.h}: 도제 4명까지 섹션 안, 임금·국궁 자리·다른 매니저와 겹치지 않음`, () => {
      for (const s of MANAGER_SLOTS) {
        for (const r of dojeRects(s, 4, section)) {
          expect(r.x0 >= 0 && r.x1 <= section.w && r.y0 >= 0 && r.y1 <= section.h).toBe(true);
          expect(overlaps(r, kingRect(section))).toBe(false);
          for (const o of MANAGER_SLOTS) {
            expect(overlaps(r, bowerRect(o, section))).toBe(false);
            if (o.name !== s.name) expect(overlaps(r, managerRect(o, section))).toBe(false);
          }
          // 자기 박스·라벨과는 앞줄(옆 배치)일 때 겹치지 않는다
          if (s.top >= 0.8) expect(overlaps(r, managerRect(s, section))).toBe(false);
        }
      }
    });
  }
});

describe("reportBubbleRect", () => {
  it("left 매니저는 박스 왼쪽, right 매니저는 박스 오른쪽(임금 열 반대쪽)", () => {
    const l = reportBubbleRect(slot("planner-dojeon"), box);
    expect(l.x1).toBe(-box.w / 2 - REPORT_BUBBLE.gap);
    const r = reportBubbleRect(slot("reviewer-sunsin"), box);
    expect(r.x0).toBe(box.w / 2 + REPORT_BUBBLE.gap);
  });

  for (const section of SECTIONS) {
    it(`${section.w}×${section.h}: 국궁 멈춤 말풍선이 임금·제자리 3명과 겹치지 않음`, () => {
      for (const s of MANAGER_SLOTS) {
        const { dx, dy } = carpetTarget(s, box, section);
        const fx = s.left * section.w + dx, fy = s.top * section.h + dy;
        const b = reportBubbleRect(s, box);
        const rect = { x0: fx + b.x0, x1: fx + b.x1, y0: fy + b.y0, y1: fy + b.y1 };
        expect(overlaps(rect, kingRect(section))).toBe(false);
        for (const o of MANAGER_SLOTS.filter((o) => o.name !== s.name)) {
          expect(overlaps(rect, managerRect(o, section))).toBe(false);
        }
        expect(rect.x0 >= 0 && rect.x1 <= section.w && rect.y0 >= 0).toBe(true);
      }
    });
  }
});
