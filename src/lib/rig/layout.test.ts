import { describe, expect, it } from "vitest";
import { KING_LABEL_H, LABEL_H, MANAGER_SLOTS, carpetTarget, managerZ, type Slot } from "./layout";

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
