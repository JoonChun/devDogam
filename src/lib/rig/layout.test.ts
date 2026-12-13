import { describe, expect, it } from "vitest";
import { CHARACTERS } from "@/lib/characters";
import {
  DOJE_H, DOJE_W, KING_LABEL_H, LABEL_H, LABEL_PILL, MANAGER_SLOTS,
  STAGE_MIN_H, STAGE_MIN_W, bowFeetY, carpetTarget, dojeCluster, kingDaisRect, managerZ, reportBubbleRect, restBubbleBlocked, restBubbleRect,
  stageOf, type Slot,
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

// ── Task 10b: 도제 클러스터·국궁 말풍선·라벨 알약 ───────────────────────────────
// 실제 섹션 크기. 1280×800·1366×768 창은 브라우저 크롬을 뺀 실제 섹션 높이(≈521·≈489).
// 좁거나(<STAGE_MIN_W) 낮은(<STAGE_MIN_H) 섹션은 캐릭터 층을 키운 설계 크기로 배치하고 축소하므로,
// 검사는 설계 좌표(stageOf)에서 한다 — 축소는 겹침·포함 관계를 보존한다.
const REAL_SECTIONS = [
  { w: 1280, h: 640 }, { w: 1280, h: 632 }, { w: 1366, h: 600 },
  { w: 1280, h: 521 }, { w: 1366, h: 489 },
  { w: 1024, h: 560 }, { w: 900, h: 520 }, { w: 768, h: 500 },
];
const SECTIONS = REAL_SECTIONS.map((r) => { const st = stageOf(r); return { w: st.w, h: st.h }; });
type Sec = { w: number; h: number };
const managerRect = (o: Slot, section: Sec): Rect => {
  const ox = o.left * section.w, oy = o.top * section.h;
  return { x0: ox - box.w / 2, x1: ox + box.w / 2, y0: oy - box.h, y1: oy + LABEL_H };
};
const kingRect = (section: Sec): Rect => ({
  x0: section.w / 2 - 40, x1: section.w / 2 + 40, y0: 0.45 * section.h - 80 - KING_LABEL_H, y1: 0.45 * section.h,
});
const bowerRect = (s: Slot, section: Sec): Rect => {
  const { dx, dy } = carpetTarget(s, box, section);
  const fx = s.left * section.w + dx, fy = s.top * section.h + dy;
  return { x0: fx - box.w / 2, x1: fx + box.w / 2, y0: fy - box.h, y1: fy + LABEL_H };
};
/** 도제 i 의 섹션 좌표 사각형(발끝 기준 오프셋을 더함) */
const dojeRects = (s: Slot, count: number, section: Sec): Rect[] => {
  const fx = s.left * section.w, fy = s.top * section.h;
  return dojeCluster(s, count, box).map((d) => ({
    x0: fx + d.cx - DOJE_W / 2, x1: fx + d.cx + DOJE_W / 2, y0: fy + d.top, y1: fy + d.top + DOJE_H,
  }));
};
/** CHARACTERS 의 parent 로 센 매니저별 최대 도제 수 */
const maxDojes = (name: string) => Object.values(CHARACTERS).filter((c) => !c.manager && c.parent === name).length;
const inside = (r: Rect, section: Sec) => r.x0 >= 0 && r.x1 <= section.w && r.y0 >= 0 && r.y1 <= section.h;

describe("dojeCluster", () => {
  it("최대 도제 수는 CHARACTERS 기준 정도전 3·장영실 4·이순신 3·정약용 2", () => {
    expect(MANAGER_SLOTS.map((s) => maxDojes(s.name))).toEqual([3, 2, 4, 3]);
  });

  it("앞줄은 박스 옆 열(0·1번 중앙 쪽, 2·3번 가장자리 쪽, 바닥=발끝선), 뒷줄은 라벨 아래 한 줄", () => {
    const f = dojeCluster(slot("implementer-yeongsil"), 4, box);
    expect(f[0].cx).toBeLessThan(-box.w / 2); // right 매니저 → 중앙 쪽 = 왼쪽
    expect(f[1].cx).toBe(f[0].cx);
    expect(f[2].cx).toBe(-f[0].cx);
    expect([f[0].top + DOJE_H, f[2].top + DOJE_H]).toEqual([0, 0]);
    expect(f[1].top).toBe(-2 * DOJE_H);
    const b = dojeCluster(slot("planner-dojeon"), 3, box);
    expect(b.every((d) => d.top >= LABEL_H)).toBe(true);
    expect(b[1].cx - b[0].cx).toBe(DOJE_W);
  });

  it("DOJE_W 는 가장 긴 도제 라벨(도화서 화원 실측 61.7px)+알약 패딩 8 이상", () => {
    expect(DOJE_W).toBeGreaterThanOrEqual(Math.ceil(61.7 + 8));
    expect(DOJE_W).toBeGreaterThanOrEqual(66 + 8); // 리뷰 측정값 기준도 만족
  });

  for (const section of SECTIONS) {
    it(`${section.w}×${section.h}: 최대 도제 수에서 클러스터끼리·매니저·임금·단상·국궁 자리와 겹치지 않고 섹션 안`, () => {
      const all = MANAGER_SLOTS.map((s) => ({ s, rects: dojeRects(s, maxDojes(s.name), section) }));
      for (const { s, rects } of all) {
        for (const r of rects) {
          expect(inside(r, section)).toBe(true);
          expect(overlaps(r, kingRect(section))).toBe(false);
          expect(overlaps(r, kingDaisRect(section))).toBe(false);
          for (const o of MANAGER_SLOTS) {
            expect(overlaps(r, bowerRect(o, section))).toBe(false);
            expect(overlaps(r, managerRect(o, section))).toBe(false); // 자기 박스·라벨 포함
          }
          for (const other of all.filter((a) => a.s.name !== s.name)) {
            for (const q of other.rects) expect(overlaps(r, q)).toBe(false);
          }
        }
        // 같은 클러스터 안 도제끼리도 겹치지 않는다
        rects.forEach((r, i) => rects.slice(i + 1).forEach((q) => expect(overlaps(r, q)).toBe(false)));
      }
    });
  }
});

describe("stageOf", () => {
  it("폭 ≥ STAGE_MIN_W·높이 ≥ STAGE_MIN_H 면 축소 없음(1280×640·632·1366×600 결과 그대로)", () => {
    for (const r of [{ w: 1280, h: 640 }, { w: 1280, h: 632 }, { w: 1366, h: 600 }, { w: STAGE_MIN_W, h: STAGE_MIN_H }]) {
      expect(stageOf(r)).toEqual({ w: r.w, h: r.h, scale: 1 });
    }
  });

  it("좁거나 낮으면 같은 비율로 키운 설계 크기(폭 ≥ STAGE_MIN_W, 높이 ≥ STAGE_MIN_H)에 배치하고 축소", () => {
    for (const r of [{ w: 1024, h: 560 }, { w: 900, h: 520 }, { w: 768, h: 500 }, { w: 1280, h: 521 }, { w: 1366, h: 489 }, { w: 1024, h: 489 }]) {
      const st = stageOf(r);
      expect(st.scale).toBeLessThan(1);
      expect(st.w).toBeGreaterThanOrEqual(STAGE_MIN_W - 1e-9);
      expect(st.h).toBeGreaterThanOrEqual(STAGE_MIN_H - 1e-9);
      expect(Math.min(st.w - STAGE_MIN_W, st.h - STAGE_MIN_H)).toBeCloseTo(0); // 꼭 필요한 만큼만
      expect(st.w * st.scale).toBeCloseTo(r.w);
      expect(st.h * st.scale).toBeCloseTo(r.h);
    }
  });

  it("설계 좌표의 단상 막대를 축소하면 실제 섹션의 단상 막대(배경 SVG)와 같다", () => {
    const r = { w: 900, h: 520 };
    const st = stageOf(r);
    const a = kingDaisRect(st), b = kingDaisRect(r);
    for (const k of ["x0", "x1", "y0", "y1"] as const) expect(a[k] * st.scale).toBeCloseTo(b[k]);
  });
});

describe("기존 크기(1280×640·1280×632·1366×600) 결과 그대로", () => {
  for (const sec of [{ w: 1280, h: 640 }, { w: 1280, h: 632 }, { w: 1366, h: 600 }]) {
    it(`${sec.w}×${sec.h}: 국궁 발끝 = 0.45H+1.1×box.h, 뒷줄 클러스터는 중앙 쪽 24px 밀림`, () => {
      expect(bowFeetY(box, sec)).toBeCloseTo(0.45 * sec.h + 1.1 * box.h);
      expect(dojeCluster(slot("planner-dojeon"), 3, box).map((d) => d.cx)).toEqual([-74 + 24, 24, 74 + 24]);
      expect(dojeCluster(slot("reviewer-sunsin"), 3, box).map((d) => d.cx)).toEqual([-74 - 24, -24, 74 - 24]);
    });
  }
});

describe("크기 전수 검사 — 도제가 늘 보이는 겹침·잘림 없음", () => {
  const WIDTHS = [900, 960, 1024, 1100, 1152, 1200, 1240, 1280, 1366];
  const HEIGHTS = [430, 460, 489, 521, 560, 600, 640];
  for (const w of WIDTHS) {
    for (const h of HEIGHTS) {
      it(`${w}×${h}: 최대 도제 수에서 도제끼리·매니저·임금·단상·국궁 박스와 겹치지 않고 섹션 안`, () => {
        const st = stageOf({ w, h });
        const sec = { w: st.w, h: st.h };
        const all = MANAGER_SLOTS.map((s) => ({ s, rects: dojeRects(s, maxDojes(s.name), sec) }));
        const bad: string[] = [];
        for (const { s, rects } of all) {
          rects.forEach((r, i) => {
            const tag = `${s.name}#${i}`;
            if (!inside(r, sec)) bad.push(`${tag} 잘림`);
            if (overlaps(r, kingRect(sec))) bad.push(`${tag}↔임금`);
            if (overlaps(r, kingDaisRect(sec))) bad.push(`${tag}↔단상`);
            for (const o of MANAGER_SLOTS) {
              if (overlaps(r, managerRect(o, sec))) bad.push(`${tag}↔${o.name}`);
              if (overlaps(r, bowerRect(o, sec))) bad.push(`${tag}↔국궁 ${o.name}`);
            }
            for (const other of all.filter((a) => a.s.name !== s.name)) {
              other.rects.forEach((q, j) => { if (overlaps(r, q)) bad.push(`${tag}↔${other.s.name}#${j}`); });
            }
            rects.slice(i + 1).forEach((q, j) => { if (overlaps(r, q)) bad.push(`${tag}↔#${i + 1 + j}`); });
          });
        }
        expect(bad).toEqual([]);
      });
    }
  }
});

describe("kingDaisRect", () => {
  it("1280×632 에서 단상 막대 ≈ x 535~745 (slice 확대 1.28)", () => {
    const d = kingDaisRect({ w: 1280, h: 632 });
    expect(d.x0).toBeCloseTo(535.04);
    expect(d.x1).toBeCloseTo(744.96);
  });
});

describe("reportBubbleRect", () => {
  it("left 매니저는 국궁 자리 왼쪽, right 매니저는 오른쪽(임금 열 반대쪽)", () => {
    const sec = { w: 1280, h: 632 };
    expect(reportBubbleRect(slot("planner-dojeon"), box, sec).x1).toBeLessThan(-box.w / 2);
    expect(reportBubbleRect(slot("reviewer-sunsin"), box, sec).x0).toBeGreaterThan(box.w / 2);
  });

  for (const section of SECTIONS) {
    it(`${section.w}×${section.h}: 국궁 말풍선이 임금·단상 막대·국궁 박스·제자리 3명과 겹치지 않음`, () => {
      for (const s of MANAGER_SLOTS) {
        const fx = 0.5 * section.w, fy = bowFeetY(box, section);
        const b = reportBubbleRect(s, box, section);
        const rect = { x0: fx + b.x0, x1: fx + b.x1, y0: fy + b.y0, y1: fy + b.y1 };
        expect(overlaps(rect, kingRect(section))).toBe(false);
        expect(overlaps(rect, kingDaisRect(section))).toBe(false);
        expect(overlaps(rect, bowerRect(s, section))).toBe(false);
        for (const o of MANAGER_SLOTS.filter((o) => o.name !== s.name)) {
          expect(overlaps(rect, managerRect(o, section))).toBe(false);
        }
        expect(inside(rect, section)).toBe(true);
      }
    });

    it(`${section.w}×${section.h}: 국궁 박스도 단상 막대와 겹치지 않음`, () => {
      for (const s of MANAGER_SLOTS) expect(overlaps(bowerRect(s, section), kingDaisRect(section))).toBe(false);
    });
  }
});

describe("restBubbleBlocked", () => {
  it("아무도 국궁 중이 아니거나 자기 자신이 국궁 중이면 숨기지 않는다", () => {
    const sec = { w: 1280, h: 632 };
    for (const s of MANAGER_SLOTS) {
      expect(restBubbleBlocked(s, undefined, box, sec)).toBe(false);
      expect(restBubbleBlocked(s, s, box, sec)).toBe(false);
    }
  });

  for (const section of SECTIONS) {
    it(`${section.w}×${section.h}: 숨기지 않은 제자리 말풍선은 국궁 말풍선과 겹치지 않는다`, () => {
      const fx = 0.5 * section.w, fy = bowFeetY(box, section);
      for (const rep of MANAGER_SLOTS) {
        const b = reportBubbleRect(rep, box, section);
        const rb = { x0: fx + b.x0, x1: fx + b.x1, y0: fy + b.y0, y1: fy + b.y1 };
        for (const s of MANAGER_SLOTS.filter((o) => o.name !== rep.name)) {
          if (!restBubbleBlocked(s, rep, box, section)) expect(overlaps(rb, restBubbleRect(s, box, section))).toBe(false);
        }
      }
    });
  }

  it("1280×632 실측 겹침: 장영실 국궁 ↔ 이순신, 정약용 국궁 ↔ 정도전 말풍선만 숨긴다", () => {
    const sec = { w: 1280, h: 632 };
    const hidden = MANAGER_SLOTS.flatMap((rep) =>
      MANAGER_SLOTS.filter((s) => restBubbleBlocked(s, rep, box, sec)).map((s) => `${rep.name}>${s.name}`),
    );
    expect(hidden.sort()).toEqual(["ideator-yagyong>planner-dojeon", "implementer-yeongsil>reviewer-sunsin"]);
  });
});

describe("LABEL_PILL", () => {
  const lin = (c: number) => { const v = c / 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
  const lum = ([r, g, b]: readonly number[]) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  const hex = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const over = (bg: number[]) => LABEL_PILL.rgb.map((c, i) => LABEL_PILL.alpha * c + (1 - LABEL_PILL.alpha) * bg[i]);
  const contrast = (a: readonly number[], b: readonly number[]) => {
    const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x);
    return (l1 + 0.05) / (l2 + 0.05);
  };
  const INK = hex("#2A1F14");
  for (const [where, bg] of [["카펫", "#8B0000"], ["계단", "#7A0000"], ["후벽", "#efe4c8"], ["마루", "#e8d9b5"], ["기둥", "#A52A2A"], ["단상", "#2D2926"]] as const) {
    it(`먹 라벨 대비 ≥ 4.5 — ${where}(${bg}) 위`, () => {
      expect(contrast(INK, over(hex(bg)))).toBeGreaterThanOrEqual(4.5);
    });
  }
  it("알약 없이 카펫 위 먹 글씨는 4.5 미만(알약이 필요한 이유)", () => {
    expect(contrast(INK, hex("#8B0000"))).toBeLessThan(4.5);
  });
});
