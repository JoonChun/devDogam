// ── 월드 리듀서 ② 시나리오 시험 (Task 7) ─────────────────────────────────────
// scripts/replay-scenarios.json 6종을 runScenario 로 돌려 국궁 횟수·시각을 고정한다 (스펙 §5.3)

import { describe, it, expect } from "vitest";
import scenarios from "../../../scripts/replay-scenarios.json";
import type { Scenario } from "./types";
import { MANAGER_NAMES } from "./types";
import { REPORT_MS } from "./constants";
import { runScenario, T0 } from "./testing";

const all = scenarios as Scenario[];
const S = (n: string): Scenario => {
  const s = all.find((x) => x.name === n);
  if (!s) throw new Error(`시나리오 없음: ${n}`);
  return s;
};
const t0 = T0;

describe("시나리오 6종", () => {
  it("explore-parallel: 정약용 국궁 1번, 7000ms 이후", () => {
    const { bows } = runScenario(S("explore-parallel"));
    expect(bows).toEqual([{ name: "ideator-yagyong", at: t0 + 7000, animate: true }]);
  });

  it("nested-delegation: 정도전 국궁 1번", () => {
    const { bows } = runScenario(S("nested-delegation"));
    expect(bows.map((b) => b.name)).toEqual(["planner-dojeon"]);
    expect(bows[0].at).toBe(t0 + 6000);
  });

  it("long-task: 90초·5분·9분 시점에 working, 끝에 국궁 1번", () => {
    const s = S("long-task");
    for (const until of [90_000, 300_000, 540_000]) {
      const { bows, world } = runScenario(s, { until });
      expect(world.managers["implementer-yeongsil"].body).toBe("working");
      expect(bows).toEqual([]);
    }
    const { bows, world } = runScenario(s);
    expect(bows).toEqual([{ name: "implementer-yeongsil", at: t0 + 600_000, animate: true }]);
    expect(world.managers["implementer-yeongsil"].body).toBe("idle");
  });

  it("disconnect: 리셋 뒤 늦은 end 는 무시 → 국궁 0번", () => {
    const { bows, world } = runScenario(S("disconnect"));
    expect(bows).toEqual([]);
    expect(world.managers["planner-dojeon"].body).toBe("idle");
  });

  it("all-four-end: 4번, 시작 간격 ≥ 2400ms, 모두 animate", () => {
    const { bows, world } = runScenario(S("all-four-end"));
    expect(bows).toHaveLength(4);
    expect(new Set(bows.map((b) => b.name))).toEqual(new Set(MANAGER_NAMES));
    expect(bows[0].at).toBe(t0 + 10_000);
    for (let i = 1; i < bows.length; i++) {
      expect(bows[i].at - bows[i - 1].at).toBeGreaterThanOrEqual(REPORT_MS);
    }
    expect(bows.every((b) => b.animate)).toBe(true);
    expect(world.carpet.owner).toBeNull();
    for (const m of MANAGER_NAMES) expect(world.managers[m].body).toBe("idle");
  });

  it("same-manager-consecutive: 이순신 국궁 정확히 2번", () => {
    const { bows } = runScenario(S("same-manager-consecutive"));
    expect(bows).toHaveLength(2);
    expect(bows.every((b) => b.name === "reviewer-sunsin")).toBe(true);
    expect(bows[1].at - bows[0].at).toBeGreaterThanOrEqual(REPORT_MS);
  });

  it("숨은 탭에서 4명 종료 → 돌아와도 국궁 0번, 4명 idle·animate:false", () => {
    const { bows, world } = runScenario(S("all-four-end"), { hiddenRanges: [[5_000, 20_000]] });
    expect(bows).toEqual([]);
    for (const m of MANAGER_NAMES) {
      expect(world.managers[m]).toMatchObject({ body: "idle", animate: false });
    }
    expect(world.hidden).toBe(false);
  });
});
