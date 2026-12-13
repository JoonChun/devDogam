// ── 월드 드라이버 단위 시험 (Task 8) ─────────────────────────────────────────
// 가짜 deps + vi.useFakeTimers(). 타이머 수는 가짜 deps 의 살아 있는 핸들 집합으로 센다.

import { describe, it, expect, beforeEach, afterEach, vi } from "vitest";
import type { AgentEvent, AgentEventType } from "@/types/events";
import type { World, WorldInput } from "./types";
import { createWorld, reduce, nextDeadline } from "./world";
import { SUMMON_MS } from "./constants";
import { startWorldDriver } from "./worldDriver";
import type { WorldDriverDeps } from "./worldDriver";

const T0 = 1_000_000;

interface Fake {
  deps: WorldDriverDeps;
  dispatched: WorldInput[];
  liveTimers: Set<ReturnType<typeof setTimeout>>;
  timerDelays: number[];
  resetActive: ReturnType<typeof vi.fn>;
  emitEvent(e: AgentEvent): void;
  openConnection(): void;
  setHidden(h: boolean): void;
  /** 드라이버 밖에서 월드를 바꾼다(다른 경로의 디스패치 흉내) */
  setWorld(w: World): void;
  world(): World;
  listenerCounts(): number;
}

function makeFake(opts: { hidden?: boolean; world?: World; reducer?: (w: World, i: WorldInput) => World } = {}): Fake {
  let world = opts.world ?? createWorld(T0);
  let hidden = opts.hidden ?? false;
  const reducer = opts.reducer ?? reduce;
  const worldSubs = new Set<() => void>();
  const eventSubs = new Set<(e: AgentEvent) => void>();
  const connSubs = new Set<() => void>();
  const visSubs = new Set<() => void>();
  const liveTimers = new Set<ReturnType<typeof setTimeout>>();
  const timerDelays: number[] = [];
  const dispatched: WorldInput[] = [];
  const resetActive = vi.fn();
  const setWorld = (w: World) => {
    if (w === world) return;
    world = w;
    for (const cb of [...worldSubs]) cb();
  };
  const sub = <T>(set: Set<T>, cb: T) => { set.add(cb); return () => { set.delete(cb); }; };

  const deps: WorldDriverDeps = {
    now: () => Date.now(),
    dispatch: (i) => { dispatched.push(i); setWorld(reducer(world, i)); },
    getWorld: () => world,
    subscribeWorld: (cb) => sub(worldSubs, cb),
    subscribeEvent: (cb) => sub(eventSubs, cb),
    subscribeConnectionOpen: (cb) => sub(connSubs, cb),
    isHidden: () => hidden,
    subscribeVisibility: (cb) => sub(visSubs, cb),
    setTimer: (fn, ms) => {
      timerDelays.push(ms);
      const h = setTimeout(() => { liveTimers.delete(h); fn(); }, ms);
      liveTimers.add(h);
      return h;
    },
    clearTimer: (h) => {
      const handle = h as ReturnType<typeof setTimeout>;
      clearTimeout(handle);
      liveTimers.delete(handle);
    },
    resetActive,
  };
  return {
    deps, dispatched, liveTimers, timerDelays, resetActive,
    emitEvent: (e) => { for (const cb of [...eventSubs]) cb(e); },
    openConnection: () => { for (const cb of [...connSubs]) cb(); },
    setHidden: (h) => { hidden = h; for (const cb of [...visSubs]) cb(); },
    setWorld,
    world: () => world,
    listenerCounts: () => worldSubs.size + eventSubs.size + connSubs.size + visSubs.size,
  };
}

let seq = 0;
const agentEvent = (type: AgentEventType, agentName: string, agentId?: string): AgentEvent =>
  ({ id: `e${++seq}`, timestamp: Date.now(), type, agentName, taskId: "t", agentId });

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(T0);
});
afterEach(() => {
  vi.useRealTimers();
});

describe("startWorldDriver", () => {
  it("시작 시 visibility 입력 1번 (현재 isHidden 값)", () => {
    const f = makeFake({ hidden: true });
    const stop = startWorldDriver(f.deps);
    expect(f.dispatched).toEqual([{ kind: "visibility", hidden: true, now: T0 }]);
    stop();

    const g = makeFake({ hidden: false });
    const stop2 = startWorldDriver(g.deps);
    expect(g.dispatched).toEqual([{ kind: "visibility", hidden: false, now: T0 }]);
    stop2();
  });

  it("이벤트 콜백 → {kind:'event', event, now} 디스패치", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    vi.setSystemTime(T0 + 50);
    const e = agentEvent("agent_start", "planner-dojeon", "p1");
    f.emitEvent(e);
    expect(f.dispatched.at(-1)).toEqual({ kind: "event", event: e, now: T0 + 50 });
    expect(f.world().managers["planner-dojeon"].body).toBe("summoned");
    stop();
  });

  it("가시성 변경 → visibility 디스패치", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    vi.setSystemTime(T0 + 10);
    f.setHidden(true);
    expect(f.dispatched.at(-1)).toEqual({ kind: "visibility", hidden: true, now: T0 + 10 });
    stop();
  });

  it("연결 열림 → connection 디스패치 + resetActive() 1번", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    expect(f.resetActive).not.toHaveBeenCalled();
    vi.setSystemTime(T0 + 20);
    f.openConnection();
    expect(f.dispatched.at(-1)).toEqual({ kind: "connection", now: T0 + 20 });
    expect(f.dispatched.filter(i => i.kind === "connection")).toHaveLength(1);
    expect(f.resetActive).toHaveBeenCalledTimes(1);
    stop();
  });

  it("nextDeadline 이 t+400 이면 400ms 뒤 tick 1번, 타이머는 항상 1개", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    expect(f.liveTimers.size).toBe(0);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1"));
    expect(nextDeadline(f.world())).toBe(T0 + SUMMON_MS);
    expect(f.liveTimers.size).toBe(1);
    expect(f.timerDelays.at(-1)).toBe(400);

    vi.advanceTimersByTime(399);
    expect(f.dispatched.filter(i => i.kind === "tick")).toHaveLength(0);
    vi.advanceTimersByTime(1);
    const ticks = f.dispatched.filter(i => i.kind === "tick");
    expect(ticks).toEqual([{ kind: "tick", now: T0 + 400 }]);
    expect(f.world().managers["planner-dojeon"].body).toBe("working");
    // working 중엔 안전 상한(30분) 마감 타이머 1개
    expect(f.liveTimers.size).toBe(1);
    stop();
  });

  it("그 사이 월드가 다시 바뀌면 이전 타이머 해제 — 살아 있는 타이머는 1개", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1"));
    expect(f.liveTimers.size).toBe(1);
    const first = [...f.liveTimers][0];
    vi.advanceTimersByTime(100);
    f.emitEvent(agentEvent("agent_start", "implementer-yeongsil", "y1"));
    expect(f.liveTimers.size).toBe(1);
    expect(f.liveTimers.has(first)).toBe(false);
    // 다음 마감은 여전히 정도전의 t0+400 → 남은 300ms
    expect(f.timerDelays.at(-1)).toBe(300);
    vi.advanceTimersByTime(300);
    expect(f.dispatched.filter(i => i.kind === "tick")).toEqual([{ kind: "tick", now: T0 + 400 }]);
    expect(f.liveTimers.size).toBe(1);
    stop();
  });

  it("tick 뒤 월드 참조가 그대로여도 nextDeadline 으로 다시 건다 (과거 마감 → 0ms)", () => {
    // 첫 tick 만 무시하는 리듀서 → 첫 tick 뒤 월드 참조 불변(구독 콜백 없음)
    let ignored = 0;
    const f = makeFake({ reducer: (w, i) => (i.kind === "tick" && ignored++ === 0 ? w : reduce(w, i)) });
    const stop = startWorldDriver(f.deps);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1"));
    expect(f.timerDelays).toEqual([400]);
    vi.advanceTimersByTime(400);
    // 첫 tick(무시) → 0ms 로 다시 걸림. fake-timers 는 tick 도중 건 0ms 타이머를 1ms 뒤로 미룬다
    expect(f.timerDelays).toEqual([400, 0]);
    expect(f.liveTimers.size).toBe(1);
    vi.advanceTimersByTime(1);
    // 둘째 tick 이 마감 처리
    expect(f.timerDelays.slice(0, 2)).toEqual([400, 0]);
    expect(f.dispatched.filter(i => i.kind === "tick")).toHaveLength(2);
    expect(f.world().managers["planner-dojeon"].body).toBe("working");
    expect(f.liveTimers.size).toBe(1);
    stop();
  });

  it("타이머가 1ms 일찍 깨면 남은 1ms 로 다시 걸고, 그때 마감 처리", () => {
    const f = makeFake();
    let skew = 1;
    // now() 가 1ms 덜 흐른 값을 돌려줘 타이머가 일찍 깬 상황을 만든다
    f.deps.now = () => Date.now() - skew;
    const stop = startWorldDriver(f.deps);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1")); // now = T0-1 → until = T0+399
    vi.advanceTimersByTime(400); // 시스템 T0+400, now() = T0+399 → 마감 처리됨
    // 일찍 깬 상황: 새 시작 이벤트 후 skew 를 키워 마감 직전 tick 이 되게
    f.emitEvent(agentEvent("agent_start", "reviewer-sunsin", "r1")); // now = T0+399 → until = T0+799
    skew = 2;
    vi.advanceTimersByTime(400); // now() = T0+798 < 799 → 아무것도 안 바뀜
    expect(f.world().managers["reviewer-sunsin"].body).toBe("summoned");
    expect(f.liveTimers.size).toBe(1);
    expect(f.timerDelays.at(-1)).toBe(1);
    skew = 1;
    vi.advanceTimersByTime(1);
    expect(f.world().managers["reviewer-sunsin"].body).toBe("working");
    expect(f.liveTimers.size).toBe(1);
    stop();
  });

  it("nextDeadline 이 null 이면 타이머 없음", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    expect(nextDeadline(f.world())).toBeNull();
    expect(f.liveTimers.size).toBe(0);
    expect(f.timerDelays).toEqual([]);
    stop();
  });

  it("nextDeadline 이 과거 시각이면 0ms", () => {
    const past = reduce(createWorld(T0 - 5000), { kind: "event", now: T0 - 5000, event: agentEvent("agent_start", "planner-dojeon", "p1") });
    expect(nextDeadline(past)).toBe(T0 - 4600);
    const f = makeFake({ world: past, reducer: (w, i) => (i.kind === "visibility" ? w : reduce(w, i)) });
    const stop = startWorldDriver(f.deps);
    expect(f.timerDelays).toEqual([0]);
    expect(f.liveTimers.size).toBe(1);
    stop();
  });

  it("정리 함수 뒤에는 어떤 디스패치도 없다 (타이머·이벤트·연결·가시성·월드 변경)", () => {
    const f = makeFake();
    const stop = startWorldDriver(f.deps);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1"));
    expect(f.liveTimers.size).toBe(1);
    const count = f.dispatched.length;
    stop();
    expect(f.liveTimers.size).toBe(0);
    expect(f.listenerCounts()).toBe(0);
    f.emitEvent(agentEvent("agent_end", "planner-dojeon", "p1"));
    f.openConnection();
    f.setHidden(true);
    f.setWorld(reduce(f.world(), { kind: "tick", now: T0 + 400 }));
    vi.advanceTimersByTime(10 * 60 * 60 * 1000);
    expect(f.dispatched.length).toBe(count);
    expect(f.resetActive).not.toHaveBeenCalled();
    expect(f.liveTimers.size).toBe(0);
  });

  it("정리 함수가 타이머 콜백 도중 불려도 다시 걸지 않는다", () => {
    const f = makeFake();
    let stop: () => void = () => {};
    const inner = f.deps.dispatch;
    f.deps.dispatch = (i) => { inner(i); if (i.kind === "tick") stop(); };
    stop = startWorldDriver(f.deps);
    f.emitEvent(agentEvent("agent_start", "planner-dojeon", "p1"));
    vi.advanceTimersByTime(400);
    expect(f.liveTimers.size).toBe(0);
  });
});
