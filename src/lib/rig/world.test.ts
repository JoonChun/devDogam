// ── 월드 리듀서 ① 단위 시험 (Task 6) ─────────────────────────────────────────
// 진행 수 집계·바쁨·불림·국궁 요청 (스펙 §5.3)

import { describe, it, expect } from "vitest";
import type { AgentEventType } from "@/types/events";
import type { ManagerName, World, WorldInput } from "./types";
import { MANAGER_NAMES } from "./types";
import { createWorld, reduce, busy, activeDojes, nextDeadline } from "./world";
import { ACTIVE_SAFETY_CAP_MS, DONE_MS, REJECT_MS, REPORT_MS, SUMMON_MS } from "./constants";
import { stepWorld } from "./testing";
import type { Bow } from "./testing";

const t0 = 1_000_000;
const ev = (type: AgentEventType, agentName: string, extra: { at?: number; id?: string; agentId?: string } = {}): WorldInput => ({
  kind: "event", now: t0 + (extra.at ?? 0),
  event: { id: extra.id ?? `${type}-${agentName}-${extra.agentId ?? ""}-${extra.at ?? 0}`, timestamp: 0, type, agentName, taskId: "t", agentId: extra.agentId } });
// 국궁 요청 판정: Task 7 이 카펫 배정을 넣으면 빈 카펫에서는 바로 report 가 되므로 queue 만 보면 안 된다
const isBowRequested = (w: World, m: ManagerName) => w.carpet.queue.some(r => r.name === m) || w.carpet.owner === m;
const bowCount = (w: World, m: ManagerName) =>
  w.carpet.queue.filter(r => r.name === m).length + (w.carpet.owner === m ? 1 : 0);
/** 카펫을 이순신이 차지한(report 중) 월드 — Task 7 의 즉시 배정 없이 대기열을 보려는 시험용 */
const occupied = (w: World): World => ({ ...w,
  managers: { ...w.managers, "reviewer-sunsin": { body:"report", since:t0, until:t0+60_000, animate:true } },
  carpet: { ...w.carpet, owner: "reviewer-sunsin" } });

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
    // 카펫을 다른 매니저가 차지한 상태 → 요청은 대기열에 남고 대기 자세는 기본 상태(idle)
    let w = reduce(occupied(createWorld(t0)), ev("agent_start","planner-dojeon",{agentId:"p1"}));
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
    let w = occupied(createWorld(t0)); // 카펫이 비어 있으면 요청이 바로 report 가 되므로 차지해 둔다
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

// ── Task 7: 시간·카펫·숨은 탭·리셋·mock ──────────────────────────────────────
const tick = (at: number): WorldInput => ({ kind: "tick", now: t0 + at });
const vis = (hidden: boolean, at: number): WorldInput => ({ kind: "visibility", hidden, now: t0 + at });
const mock = (action: "done" | "reject", at: number, name?: ManagerName): WorldInput => ({ kind: "mock", action, name, now: t0 + at });
function run(inputs: WorldInput[], w0: World = createWorld(t0)): { w: World; bows: Bow[] } {
  const bows: Bow[] = [];
  let w = w0;
  for (const i of inputs) w = stepWorld(w, i, bows);
  return { w, bows };
}
/** 정도전 report 중(t0+100~2500), 장영실은 working 상태로 만든다 */
const dojeonReporting = (): WorldInput[] => [
  ev("agent_start","planner-dojeon",{agentId:"p1"}),
  ev("agent_start","implementer-yeongsil",{agentId:"y1"}),
  ev("agent_end","planner-dojeon",{agentId:"p1",at:100}),
  tick(400),
];

describe("world reducer ② — 시간·카펫·숨은 탭·리셋·mock", () => {
  it("start@0 → end@100: report 가 summoned 를 덮어 t0+100 에 시작, 국궁 1번", () => {
    const inputs: WorldInput[] = [ev("agent_start","planner-dojeon",{agentId:"p1"}), ev("agent_end","planner-dojeon",{agentId:"p1",at:100})];
    for (let t = 100; t <= 4000; t += 100) inputs.push(tick(t));
    const { w, bows } = run(inputs);
    expect(bows).toEqual([{ name: "planner-dojeon", at: t0 + 100, animate: true }]);
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(w.carpet).toMatchObject({ owner: null, queue: [], lastBower: "planner-dojeon" });
  });

  it("tick: summoned 는 until 에 working, report 는 REPORT_MS 뒤 기본 상태·owner 비움", () => {
    let { w } = run(dojeonReporting());
    expect(w.managers["implementer-yeongsil"].body).toBe("working");
    expect(w.managers["planner-dojeon"]).toMatchObject({ body: "report", since: t0 + 100, until: t0 + 100 + REPORT_MS });
    expect(w.carpet.owner).toBe("planner-dojeon");
    w = reduce(w, tick(100 + REPORT_MS - 1));
    expect(w.managers["planner-dojeon"].body).toBe("report");
    w = reduce(w, tick(100 + REPORT_MS));
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(w.carpet.owner).toBeNull();
    expect(w.carpet.lastBower).toBe("planner-dojeon");
  });

  it("숨기기 전부터 대기하던 요청: visibility(true) 에 접히고, visibility(false) 에 owner 도 끝난다", () => {
    let { w, bows } = run([...dojeonReporting(), ev("agent_end","implementer-yeongsil",{agentId:"y1",at:500})]);
    expect(w.carpet.queue.map(r => r.name)).toEqual(["implementer-yeongsil"]);
    ({ w, bows } = run([vis(true, 600)], w));
    expect(w.hidden).toBe(true);
    expect(w.carpet.queue).toEqual([]);
    expect(w.managers["implementer-yeongsil"]).toMatchObject({ body: "idle", animate: false });
    expect(w.managers["planner-dojeon"].body).toBe("report");
    ({ w, bows } = run([vis(false, 700)], w));
    expect(w.hidden).toBe(false);
    expect(w.managers["planner-dojeon"]).toMatchObject({ body: "idle", animate: false, until: null });
    expect(w.carpet.owner).toBeNull();
    expect(bows).toEqual([]);
  });

  it("숨김 중 생긴 국궁 요청은 대기열에 넣지 않고 기본 상태만", () => {
    const { w, bows } = run([
      ev("agent_start","planner-dojeon",{agentId:"p1"}), tick(400), vis(true, 1000),
      ev("agent_end","planner-dojeon",{agentId:"p1",at:2000}),
    ]);
    expect(bows).toEqual([]);
    expect(w.carpet).toMatchObject({ owner: null, queue: [] });
    expect(w.managers["planner-dojeon"]).toMatchObject({ body: "idle", animate: false });
  });

  it("working 만 있는 월드: nextDeadline = t0 + 30분", () => {
    const { w } = run([ev("agent_start","planner-dojeon",{agentId:"p1"}), tick(SUMMON_MS)]);
    expect(w.managers["planner-dojeon"].body).toBe("working");
    expect(nextDeadline(w)).toBe(t0 + 1_800_000);
  });

  it("nextDeadline: report 중이면 그 until", () => {
    const { w } = run(dojeonReporting());
    expect(nextDeadline(w)).toBe(t0 + 100 + REPORT_MS);
  });

  it("대기 10초 초과(늦은 타이머): 애니 없이 idle, 국궁은 정도전만", () => {
    const { w, bows } = run([...dojeonReporting(), ev("agent_end","implementer-yeongsil",{agentId:"y1",at:500}), tick(15_000)]);
    expect(bows.map(b => b.name)).toEqual(["planner-dojeon"]);
    expect(w.managers["implementer-yeongsil"]).toMatchObject({ body: "idle", animate: false });
    expect(w.carpet).toMatchObject({ owner: null, queue: [] });
  });

  it("대기 중 다시 바빠지면 대기 취소: 정도전 종료 뒤 장영실 국궁 없음, working", () => {
    const inputs: WorldInput[] = [...dojeonReporting(),
      ev("agent_end","implementer-yeongsil",{agentId:"y1",at:500}),
      ev("agent_start","implementer-yeongsil",{agentId:"y2",at:800})];
    for (let t = 900; t <= 6000; t += 100) inputs.push(tick(t));
    const { w, bows } = run(inputs);
    expect(bows.map(b => b.name)).toEqual(["planner-dojeon"]);
    expect(w.managers["implementer-yeongsil"].body).toBe("working");
    expect(w.carpet.queue).toEqual([]);
  });

  it("30분 상한: start 뒤 tick(t0+30분+1) → busy 0, 국궁 없음, idle", () => {
    const { w, bows } = run([ev("agent_start","planner-dojeon",{agentId:"p1"}), tick(ACTIVE_SAFETY_CAP_MS + 1)]);
    expect(busy(w,"planner-dojeon")).toBe(0);
    expect(bows).toEqual([]);
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(w.carpet).toMatchObject({ owner: null, queue: [] });
  });

  it("30분 상한 경계: tick 이 정확히 t0+30분(nextDeadline)이면 제거 → busy 0, idle, 국궁 없음, nextDeadline null", () => {
    const start = ev("agent_start","planner-dojeon",{agentId:"p1"});
    const w1 = reduce(reduce(createWorld(t0), start), tick(SUMMON_MS));
    expect(nextDeadline(w1)).toBe(t0 + ACTIVE_SAFETY_CAP_MS);
    const { w, bows } = run([start, tick(ACTIVE_SAFETY_CAP_MS)]);
    expect(busy(w,"planner-dojeon")).toBe(0);
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    expect(bows).toEqual([]);
    expect(w.carpet).toMatchObject({ owner: null, queue: [] });
    expect(nextDeadline(w)).toBeNull();
  });

  it("이미 report 중인 매니저의 새 요청은 현재 국궁이 끝난 뒤 처리", () => {
    const inputs: WorldInput[] = [ev("agent_start","reviewer-sunsin",{agentId:"r1"}),
      ev("agent_end","reviewer-sunsin",{agentId:"r1",at:100}),
      ev("agent_start","reviewer-sunsin",{agentId:"r2",at:500}),
      ev("agent_end","reviewer-sunsin",{agentId:"r2",at:600})];
    let r = run(inputs);
    expect(r.w.carpet.owner).toBe("reviewer-sunsin");
    expect(r.w.carpet.queue.map(q => q.name)).toEqual(["reviewer-sunsin"]);
    r = run([tick(100 + REPORT_MS)], r.w);
    expect(r.bows).toEqual([{ name: "reviewer-sunsin", at: t0 + 100 + REPORT_MS, animate: true }]);
  });

  it("방금 국궁한 매니저의 다음 요청은 대기열 맨 뒤로", () => {
    // 이순신 report 중 이순신 재요청 → 그 뒤 정도전 요청. 이순신 국궁이 끝나면 정도전이 먼저
    const inputs: WorldInput[] = [ev("agent_start","reviewer-sunsin",{agentId:"r1"}),
      ev("agent_start","planner-dojeon",{agentId:"p1"}),
      ev("agent_end","reviewer-sunsin",{agentId:"r1",at:100}),
      ev("agent_start","reviewer-sunsin",{agentId:"r2",at:200}),
      ev("agent_end","reviewer-sunsin",{agentId:"r2",at:300}),
      ev("agent_end","planner-dojeon",{agentId:"p1",at:400})];
    const r0 = run(inputs);
    expect(r0.w.carpet.queue.map(q => q.name)).toEqual(["reviewer-sunsin","planner-dojeon"]);
    const r = run([tick(100 + REPORT_MS)], r0.w);
    expect(r.bows.map(b => b.name)).toEqual(["planner-dojeon"]);
    expect(r.w.carpet.queue.map(q => q.name)).toEqual(["reviewer-sunsin"]);
  });

  it("connection: 4명 idle·animate:false, running 비움, 카펫 비움, seen 유지", () => {
    const { w } = run([...dojeonReporting(), ev("agent_end","implementer-yeongsil",{agentId:"y1",at:500}), { kind: "connection", now: t0 + 600 }]);
    for (const m of MANAGER_NAMES) expect(w.managers[m]).toMatchObject({ body: "idle", animate: false, until: null, since: t0 + 600 });
    expect(w.running).toEqual({});
    expect(w.carpet).toEqual({ owner: null, queue: [], lastBower: null });
    expect(w.seen.length).toBe(4);
  });

  it("mock done: name 이 있으면 그 매니저만, 없으면 report·summoned 가 아닌 전원 → done, DONE_MS 뒤 기본 상태", () => {
    let { w } = run([mock("done", 0, "ideator-yagyong")]);
    expect(w.managers["ideator-yagyong"]).toMatchObject({ body: "done", until: t0 + DONE_MS, animate: true });
    expect(w.managers["planner-dojeon"].body).toBe("idle");
    ({ w } = run([...dojeonReporting(), ev("agent_start","reviewer-sunsin",{agentId:"r1",at:450}), mock("done", 500)]));
    expect(w.managers["planner-dojeon"].body).toBe("report");
    expect(w.managers["reviewer-sunsin"].body).toBe("summoned");
    expect(w.managers["implementer-yeongsil"].body).toBe("done");
    expect(w.managers["ideator-yagyong"].body).toBe("done");
    w = reduce(w, tick(500 + DONE_MS));
    expect(w.managers["implementer-yeongsil"].body).toBe("working");
    expect(w.managers["ideator-yagyong"].body).toBe("idle");
  });

  it("task_end 이벤트는 mock done(name 없음)과 같다", () => {
    const w = reduce(createWorld(t0), ev("task_end","king",{at:10}));
    for (const m of MANAGER_NAMES) expect(w.managers[m]).toMatchObject({ body: "done", until: t0 + 10 + DONE_MS });
  });

  it("mock reject: 정도전 name 은 무시, 이순신은 reject 후 1600ms 뒤 idle", () => {
    const w0 = createWorld(t0);
    const w1 = reduce(w0, mock("reject", 0, "planner-dojeon"));
    expect(w1.managers).toEqual(w0.managers);
    let w = reduce(w0, mock("reject", 0, "reviewer-sunsin"));
    expect(w.managers["reviewer-sunsin"]).toMatchObject({ body: "reject", until: t0 + REJECT_MS });
    expect(REJECT_MS).toBe(1600);
    w = reduce(w, tick(REJECT_MS - 1));
    expect(w.managers["reviewer-sunsin"].body).toBe("reject");
    w = reduce(w, tick(REJECT_MS));
    expect(w.managers["reviewer-sunsin"]).toMatchObject({ body: "idle", until: null });
  });

  it("tick·visibility·connection·mock 도 입력 월드를 바꾸지 않는다", () => {
    let w = run([...dojeonReporting(), ev("agent_end","implementer-yeongsil",{agentId:"y1",at:500})]).w;
    const inputs: WorldInput[] = [mock("done", 600), mock("reject", 700), tick(1200), vis(true, 1300), vis(false, 1400),
      tick(ACTIVE_SAFETY_CAP_MS + 1), { kind: "connection", now: t0 + ACTIVE_SAFETY_CAP_MS + 2 }];
    for (const input of inputs) {
      const before = structuredClone(w);
      const next = reduce(w, input);
      expect(w).toEqual(before);
      w = next;
    }
  });

  it("mock reject: report 중인 이순신은 바꾸지 않는다", () => {
    const { w } = run([ev("agent_start","reviewer-sunsin",{agentId:"r1"}), ev("agent_end","reviewer-sunsin",{agentId:"r1",at:100}), mock("reject", 200)]);
    expect(w.managers["reviewer-sunsin"].body).toBe("report");
  });
});

describe("world reducer — 이름이 다른 agent_end (SubagentStop 에 agent_type 이 없을 때)", () => {
  it("unknown 이름의 end 라도 agentId 가 맞으면 원래 이름에서 지우고 그 매니저가 국궁", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","Explore",{agentId:"x1"}));
    expect(busy(w,"ideator-yagyong")).toBe(1);
    w = reduce(w, ev("agent_end","unknown",{agentId:"x1",at:500}));
    expect(busy(w,"ideator-yagyong")).toBe(0);
    expect(w.running["research-jeja"] ?? []).toHaveLength(0);
    expect(isBowRequested(w,"ideator-yagyong")).toBe(true);
  });

  it("다른 매니저 소속 이름의 end 라도 agentId 가 실행 중인 쪽에서 지운다", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","security-chukhu",{agentId:"c1"}));
    w = reduce(w, ev("agent_end","general-purpose",{agentId:"c1",at:500}));
    expect(busy(w,"reviewer-sunsin")).toBe(0);
    expect(isBowRequested(w,"reviewer-sunsin")).toBe(true);
    expect(isBowRequested(w,"implementer-yeongsil")).toBe(false);
  });

  it("agentId 가 어디에도 없으면 무시", () => {
    let w = createWorld(t0);
    w = reduce(w, ev("agent_start","Explore",{agentId:"x1"}));
    w = reduce(w, ev("agent_end","unknown",{agentId:"zz",at:500}));
    expect(busy(w,"ideator-yagyong")).toBe(1);
  });
});
