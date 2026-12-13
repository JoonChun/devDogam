// ── 월드 리듀서 ① 단위 시험 (Task 6) ─────────────────────────────────────────
// 진행 수 집계·바쁨·불림·국궁 요청 (스펙 §5.3)

import { describe, it, expect } from "vitest";
import type { AgentEventType } from "@/types/events";
import type { ManagerName, World, WorldInput } from "./types";
import { MANAGER_NAMES } from "./types";
import { createWorld, reduce, busy, activeDojes, nextDeadline } from "./world";
import { ACTIVE_SAFETY_CAP_MS, SUMMON_MS } from "./constants";

const t0 = 1_000_000;
const ev = (type: AgentEventType, agentName: string, extra: { at?: number; id?: string; agentId?: string } = {}): WorldInput => ({
  kind: "event", now: t0 + (extra.at ?? 0),
  event: { id: extra.id ?? `${type}-${agentName}-${extra.agentId ?? ""}-${extra.at ?? 0}`, timestamp: 0, type, agentName, taskId: "t", agentId: extra.agentId } });
// 국궁 요청 판정: Task 7 이 카펫 배정을 넣으면 빈 카펫에서는 바로 report 가 되므로 queue 만 보면 안 된다
const isBowRequested = (w: World, m: ManagerName) => w.carpet.queue.some(r => r.name === m) || w.carpet.owner === m;
const bowCount = (w: World, m: ManagerName) =>
  w.carpet.queue.filter(r => r.name === m).length + (w.carpet.owner === m ? 1 : 0);

describe("world reducer ① — 집계·바쁨·불림·국궁 요청", () => {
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
    expect(w.managers["planner-dojeon"]).toMatchObject({ body:"summoned", since: t0, until: t0+400, animate:true });
    expect(SUMMON_MS).toBe(400);
  });

  it("중첩 위임: 국궁 요청은 매니저 end 에서 1건", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planner-dojeon",{agentId:"p1"}));
    w = reduce(w, ev("agent_start","planning-hojo",{agentId:"h1",at:100}));
    w = reduce(w, ev("agent_end","planning-hojo",{agentId:"h1",at:200}));
    w = reduce(w, ev("agent_start","docs-sagwan",{agentId:"s1",at:300}));
    w = reduce(w, ev("agent_end","docs-sagwan",{agentId:"s1",at:400}));
    expect(busy(w,"planner-dojeon")).toBe(1);
    expect(isBowRequested(w,"planner-dojeon")).toBe(false);
    w = reduce(w, ev("agent_end","planner-dojeon",{agentId:"p1",at:500}));
    expect(busy(w,"planner-dojeon")).toBe(0);
    expect(isBowRequested(w,"planner-dojeon")).toBe(true);
    expect(bowCount(w,"planner-dojeon")).toBe(1);
  });

  it("도제만 불려도 부모 매니저가 summoned 되고 끝나면 국궁 요청", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","security-chukhu",{agentId:"c1"}));
    expect(w.managers["reviewer-sunsin"].body).toBe("summoned");
    expect(busy(w,"reviewer-sunsin")).toBe(1);
    w = reduce(w, ev("agent_end","security-chukhu",{agentId:"c1",at:3000}));
    expect(busy(w,"reviewer-sunsin")).toBe(0);
    expect(isBowRequested(w,"reviewer-sunsin")).toBe(true);
    expect(bowCount(w,"reviewer-sunsin")).toBe(1);
    for (const m of MANAGER_NAMES.filter(n => n !== "reviewer-sunsin")) {
      expect(w.managers[m].body).toBe("idle");
      expect(isBowRequested(w, m)).toBe(false);
    }
  });

  it("카운터 모드(agentId 없음)도 0 아래로 내려가지 않는다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","implementer-yeongsil"));
    expect(busy(w,"implementer-yeongsil")).toBe(1);
    w = reduce(w, ev("agent_end","implementer-yeongsil",{at:1000}));
    w = reduce(w, ev("agent_end","implementer-yeongsil",{at:2000}));
    expect(busy(w,"implementer-yeongsil")).toBe(0);
    expect(w.running["implementer-yeongsil"] ?? []).toHaveLength(0);
    expect(bowCount(w,"implementer-yeongsil")).toBe(1);
  });

  it("진행 수 0 에서 온 agent_end 는 무시", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_end","planner-dojeon",{agentId:"x"}));
    w = reduce(w, ev("agent_end","planner-dojeon",{at:10}));
    expect(isBowRequested(w,"planner-dojeon")).toBe(false);
    expect(w.carpet.queue).toHaveLength(0);
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(busy(w,"planner-dojeon")).toBe(0);
  });

  it("처음 보는 이름·king 은 무시", () => {
    let w = createWorld(t0);
    let at = 0;
    for (const name of ["my-custom-agent","unknown","king"]) {
      w = reduce(w, ev("agent_start",name,{agentId:`${name}-1`,at:at++}));
      w = reduce(w, ev("agent_start",name,{at:at++}));
      w = reduce(w, ev("agent_end",name,{agentId:`${name}-1`,at:at++}));
    }
    for (const m of MANAGER_NAMES) {
      expect(w.managers[m].body).toBe("idle");
      expect(busy(w, m)).toBe(0);
    }
    expect(Object.values(w.running).every(list => list.length === 0)).toBe(true);
    expect(w.running["my-custom-agent"]).toBeUndefined();
    expect(w.running["king"]).toBeUndefined();
    expect(w.carpet.queue).toHaveLength(0);
  });

  it("working 중 busy 가 0 이 되면 idle 로 바뀌고 요청 1건", () => {
    let w = reduce(createWorld(t0), ev("agent_start","planner-dojeon",{agentId:"p1"}));
    w = { ...w, managers: { ...w.managers, "planner-dojeon": { body:"working", since:t0+400, until:null, animate:true } } };
    w = reduce(w, ev("agent_end","planner-dojeon",{agentId:"p1",at:9000}));
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(w.managers["planner-dojeon"].since).toBe(t0+9000);
    expect(isBowRequested(w,"planner-dojeon")).toBe(true);
    expect(bowCount(w,"planner-dojeon")).toBe(1);
  });

  it("같은 id 이벤트 두 번은 한 번만 센다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planner-dojeon",{id:"dup-1"}));
    w = reduce(w, ev("agent_start","planner-dojeon",{id:"dup-1",at:50}));
    expect(busy(w,"planner-dojeon")).toBe(1);
    expect(w.seen.filter(id => id === "dup-1")).toHaveLength(1);
  });

  it("같은 agentId 의 start 가 두 번 와도(id 다름) 한 번만 센다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planner-dojeon",{agentId:"p1"}));
    w = reduce(w, ev("agent_start","planner-dojeon",{agentId:"p1",at:10}));
    expect(busy(w,"planner-dojeon")).toBe(1);
  });

  it("seen 은 최대 500개, 오래된 것부터 버린다", () => {
    let w = createWorld(t0);
    for (let i = 0; i < 510; i++) w = reduce(w, ev("agent_message","planner-dojeon",{id:`m${i}`,at:i}));
    expect(w.seen).toHaveLength(500);
    expect(w.seen[0]).toBe("m10");
    expect(w.seen[499]).toBe("m509");
  });

  it("다시 바빠지면 대기 중인 국궁 요청을 취소한다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planner-dojeon",{agentId:"p1"}));
    w = reduce(w, ev("agent_end","planner-dojeon",{agentId:"p1",at:100}));
    expect(w.carpet.queue.some(r => r.name === "planner-dojeon")).toBe(true);
    w = reduce(w, ev("agent_start","planning-hojo",{agentId:"h1",at:200}));
    expect(w.carpet.queue.some(r => r.name === "planner-dojeon")).toBe(false);
  });

  it("activeDojes 는 진행 중인 도제만", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planning-hojo",{agentId:"h1"}));
    w = reduce(w, ev("agent_start","docs-sagwan",{agentId:"s1",at:10}));
    w = reduce(w, ev("agent_end","docs-sagwan",{agentId:"s1",at:20}));
    expect(activeDojes(w,"planner-dojeon")).toEqual(["planning-hojo"]);
    expect(activeDojes(w,"reviewer-sunsin")).toEqual([]);
  });

  it("nextDeadline = 매니저 until 과 가장 오래된 진행 + 안전 상한 중 최솟값", () => {
    const w0 = createWorld(t0);
    expect(nextDeadline(w0)).toBeNull();
    const w1 = reduce(w0, ev("agent_start","planner-dojeon",{agentId:"p1"}));
    expect(nextDeadline(w1)).toBe(t0 + SUMMON_MS);
    const w2: World = { ...w1, managers: { ...w1.managers, "planner-dojeon": { body:"working", since:t0+400, until:null, animate:true } } };
    expect(nextDeadline(w2)).toBe(t0 + ACTIVE_SAFETY_CAP_MS);
  });

  it("reduce 는 입력 월드를 바꾸지 않는다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","planner-dojeon",{agentId:"p1"}));
    w = reduce(w, ev("agent_start","Explore",{agentId:"e1",at:10}));
    const inputs: WorldInput[] = [
      ev("agent_start","planning-hojo",{agentId:"h1",at:20}),
      ev("agent_end","Explore",{agentId:"e1",at:30}),
      ev("agent_end","planner-dojeon",{agentId:"p1",at:40}),
      ev("agent_start","planner-dojeon",{at:50}),
    ];
    for (const input of inputs) {
      const before = structuredClone(w);
      const next = reduce(w, input);
      expect(w).toEqual(before);
      w = next;
    }
  });
});
