// ── characters.ts king 메타 회귀 시험 ─────────────────────────────────────────
// β++ 시각 재설계 이후 CHARACTER_KEYS 수·king 위치·MANAGERS·DOJES 정합성 확인

import { describe, it, expect } from "vitest";
import {
  CHARACTERS,
  MANAGERS,
  DOJES,
  CHARACTER_KEYS,
} from "./characters";

describe("characters — king 메타 회귀", () => {
  it("CHARACTERS['king'] 존재", () => {
    expect(CHARACTERS["king"]).toBeDefined();
  });

  it("CHARACTERS['king'].manager === false", () => {
    expect(CHARACTERS["king"].manager).toBe(false);
  });

  it("MANAGERS 배열에 king 없음", () => {
    expect(MANAGERS.some((c) => c.name === "king")).toBe(false);
  });

  it("DOJES 배열에 king 없음", () => {
    expect(DOJES.some((c) => c.name === "king")).toBe(false);
  });

  it("CHARACTER_KEYS 총 17개 (king + 매니저4 + 도제12)", () => {
    expect(CHARACTER_KEYS.length).toBe(17);
  });

  it("MANAGERS는 정확히 4인", () => {
    expect(MANAGERS).toHaveLength(4);
  });

  it("DOJES는 12인 (17 - king 1 - 매니저 4)", () => {
    expect(DOJES).toHaveLength(12);
  });
});

// ── 기본 서브에이전트 별칭 ─────────────────────────────────────────────────────
import { AGENT_ALIASES, resolveAgentName } from "./characters";

describe("characters — 기본 서브에이전트 별칭", () => {
  it("모든 별칭이 실제 캐릭터를 가리킴", () => {
    for (const target of Object.values(AGENT_ALIASES)) {
      expect(CHARACTERS[target]).toBeDefined();
    }
  });

  it("Plan → 정도전, Explore → 제자", () => {
    expect(resolveAgentName("Plan")).toBe("planner-dojeon");
    expect(resolveAgentName("Explore")).toBe("research-jeja");
  });

  it("workflow-subagent → 장영실 (실제 훅 데이터에 나오는 이름)", () => {
    expect(resolveAgentName("workflow-subagent")).toBe("implementer-yeongsil");
  });

  it("기존 캐릭터 이름·모르는 이름은 그대로", () => {
    expect(resolveAgentName("reviewer-sunsin")).toBe("reviewer-sunsin");
    expect(resolveAgentName("some-custom-agent")).toBe("some-custom-agent");
  });
});
