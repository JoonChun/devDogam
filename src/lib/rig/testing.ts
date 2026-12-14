// ── 테스트 전용 시나리오 실행기 (Task 7) ──────────────────────────────────────
// scripts/replay-scenarios.json 의 단계를 리듀서에 넣고, tick 을 일정 간격으로 섞어 넣는다.
// 같은 시각에는 event(·connection) → visibility → tick 순서로 넣는다.

import type { AgentEvent } from "@/types/events";
import type { ManagerName, Scenario, World, WorldInput } from "./types";
import { MANAGER_NAMES } from "./types";
import { createWorld, reduce } from "./world";

export const T0 = 1_000_000;

export interface Bow { name: ManagerName; at: number; animate: boolean }

export interface RunOptions {
  /** tick 간격(ms). 기본 100 */
  tickMs?: number;
  /** 시나리오 시각(T0 기준 ms) — 이 시각까지의 입력만 넣고 멈춘다. 없으면 월드가 가라앉을 때까지 */
  until?: number;
  /** 탭이 숨은 구간들 [시작, 끝] (T0 기준 ms) */
  hiddenRanges?: [number, number][];
}

/** 입력 하나를 넣고, report 에 들어가거나 report 인 채 since 가 바뀐 매니저를 bows 에 적는다 */
export function stepWorld(w: World, input: WorldInput, bows: Bow[]): World {
  const next = reduce(w, input);
  for (const m of MANAGER_NAMES) {
    const a = w.managers[m];
    const b = next.managers[m];
    if (b.body === "report" && (a.body !== "report" || a.since !== b.since)) {
      bows.push({ name: m, at: b.since, animate: b.animate });
    }
  }
  return next;
}

function settled(w: World): boolean {
  return w.carpet.owner === null && w.carpet.queue.length === 0
    && MANAGER_NAMES.every((m) => w.managers[m].until === null);
}

export function runScenario(s: Scenario, opts: RunOptions = {}): { bows: Bow[]; world: World } {
  const tickMs = opts.tickMs ?? 100;
  const until = opts.until;

  // 단계 입력(event·connection) + visibility 입력을 시각순으로 (같은 시각이면 단계 먼저)
  type Timed = { at: number; order: number; input: WorldInput };
  const timed: Timed[] = [];
  s.steps.forEach((step, i) => {
    const now = T0 + step.at;
    if (step.type === "connection") {
      timed.push({ at: step.at, order: 0, input: { kind: "connection", now } });
      return;
    }
    const event: AgentEvent = {
      id: `${s.name}-${i}`,
      timestamp: now,
      type: step.type,
      agentName: step.agentName ?? "unknown",
      taskId: s.name,
      agentId: step.agentId,
    };
    timed.push({ at: step.at, order: 0, input: { kind: "event", event, now } });
  });
  for (const [start, end] of opts.hiddenRanges ?? []) {
    timed.push({ at: start, order: 1, input: { kind: "visibility", hidden: true, now: T0 + start } });
    timed.push({ at: end, order: 1, input: { kind: "visibility", hidden: false, now: T0 + end } });
  }
  timed.sort((a, b) => a.at - b.at || a.order - b.order); // 안정 정렬 → 같은 시각·같은 종류는 원래 순서

  const bows: Bow[] = [];
  let w = createWorld(T0);
  let idx = 0;
  const lastAt = timed.length > 0 ? timed[timed.length - 1].at : 0;
  const hardStop = Math.max(lastAt, until ?? 0) + 3_600_000; // 무한 루프 방지

  for (let t = 0; t <= hardStop; t += tickMs) {
    if (until !== undefined && t > until) {
      // until 이 tick 격자 사이면 그 시각까지의 남은 단계만 넣는다
      while (idx < timed.length && timed[idx].at <= until) w = stepWorld(w, timed[idx++].input, bows);
      break;
    }
    while (idx < timed.length && timed[idx].at <= t) w = stepWorld(w, timed[idx++].input, bows);
    w = stepWorld(w, { kind: "tick", now: T0 + t }, bows);
    if (until === undefined && idx >= timed.length && settled(w)) break;
  }
  return { bows, world: w };
}
