// ── 매니저 월드 리듀서 (스펙 §5.3) ────────────────────────────────────────────
// 순수 함수. reduce 는 입력 월드를 바꾸지 않고 바뀐 부분만 복사한 새 월드를 돌려준다.
// Task 6: 진행 수 집계·바쁨·불림·국궁 요청. tick·카펫 배정·visibility·connection·mock 은 Task 7.

import type { AgentEvent } from "@/types/events";
import { CHARACTERS, resolveAgentName } from "@/lib/characters";
import { ACTIVE_SAFETY_CAP_MS, SEEN_IDS_CAP, SUMMON_MS } from "./constants";
import { MANAGER_NAMES } from "./types";
import type { BodyState, ManagerName, ManagerState, World, WorldInput } from "./types";

function isManagerName(name: string): name is ManagerName {
  return (MANAGER_NAMES as readonly string[]).includes(name);
}

/** 해석된 이름의 담당 매니저. 매니저면 자신, 도제면 parent, 그 외(king·처음 보는 이름)는 null */
function managerOf(resolved: string): ManagerName | null {
  const meta = CHARACTERS[resolved];
  if (!meta) return null;
  if (meta.manager) return isManagerName(meta.name) ? meta.name : null;
  if (meta.parent && isManagerName(meta.parent)) return meta.parent;
  return null;
}

/** 매니저 m 휘하 도제 이름(CHARACTERS 순서) */
function dojesOf(m: ManagerName): string[] {
  return Object.values(CHARACTERS)
    .filter((c) => !c.manager && c.parent === m)
    .map((c) => c.name);
}

function runCount(w: World, name: string): number {
  return w.running[name]?.length ?? 0;
}

export function createWorld(now: number): World {
  const managers = {} as Record<ManagerName, ManagerState>;
  for (const m of MANAGER_NAMES) managers[m] = { body: "idle", since: now, until: null, animate: true };
  return {
    hidden: false,
    managers,
    running: {},
    carpet: { owner: null, queue: [], lastBower: null },
    seen: [],
  };
}

/** busy(m) = 자기 진행 수 + 휘하 도제 진행 수 */
export function busy(w: World, m: ManagerName): number {
  return dojesOf(m).reduce((sum, d) => sum + runCount(w, d), runCount(w, m));
}

/** 진행 중인 m 휘하 도제 */
export function activeDojes(w: World, m: ManagerName): string[] {
  return dojesOf(m).filter((d) => runCount(w, d) > 0);
}

/** 가장 가까운 마감: 매니저 until 들과 (가장 오래된 진행 at + 안전 상한) 중 최솟값 */
export function nextDeadline(w: World): number | null {
  let best: number | null = null;
  const consider = (t: number) => { if (best === null || t < best) best = t; };
  for (const m of MANAGER_NAMES) {
    const until = w.managers[m].until;
    if (until !== null) consider(until);
  }
  for (const list of Object.values(w.running)) {
    for (const entry of list) consider(entry.at + ACTIVE_SAFETY_CAP_MS);
  }
  return best;
}

// ── 내부 헬퍼 (모두 새 객체를 돌려준다) ───────────────────────────────────────

function setBody(w: World, m: ManagerName, body: BodyState, now: number, until: number | null): World {
  return { ...w, managers: { ...w.managers, [m]: { body, since: now, until, animate: !w.hidden } } };
}

/** 국궁 요청을 대기열에 넣는다. 합치기·lastBower 뒤로 보내기는 Task 7 이 여기에 붙인다 */
function enqueueBowRequest(w: World, m: ManagerName, now: number): World {
  return { ...w, carpet: { ...w.carpet, queue: [...w.carpet.queue, { name: m, requestedAt: now }] } };
}

function cancelBowRequest(w: World, m: ManagerName): World {
  if (!w.carpet.queue.some((r) => r.name === m)) return w;
  return { ...w, carpet: { ...w.carpet, queue: w.carpet.queue.filter((r) => r.name !== m) } };
}

/** 카펫 배정 지점. Task 7 에서 owner 가 비었을 때 대기열을 꺼내 report 로 바꾼다 */
function assignCarpet(w: World, _now: number): World {
  void _now;
  return w;
}

function markSeen(w: World, id: string): World {
  const seen = [...w.seen, id];
  return { ...w, seen: seen.length > SEEN_IDS_CAP ? seen.slice(seen.length - SEEN_IDS_CAP) : seen };
}

function onAgentStart(w: World, event: AgentEvent, now: number): World {
  const name = resolveAgentName(event.agentName);
  const m = managerOf(name);
  if (!m) return w;
  const key = event.agentId ?? null;
  const list = w.running[name] ?? [];
  if (key !== null && list.some((e) => e.key === key)) return w;
  const before = busy(w, m);
  let next: World = { ...w, running: { ...w.running, [name]: [...list, { key, at: now }] } };
  const body = next.managers[m].body;
  if (before === 0 && (body === "idle" || body === "done" || body === "reject")) {
    next = setBody(next, m, "summoned", now, now + SUMMON_MS);
  }
  return cancelBowRequest(next, m);
}

function onAgentEnd(w: World, event: AgentEvent, now: number): World {
  const name = resolveAgentName(event.agentName);
  const m = managerOf(name);
  if (!m) return w;
  const list = w.running[name] ?? [];
  const idx = event.agentId !== undefined
    ? list.findIndex((e) => e.key === event.agentId)
    : list.findIndex((e) => e.key === null); // 추가 순서라 첫 항목이 가장 오래된 것
  if (idx < 0) return w; // 지울 항목 없음 → 국궁 없이 무시
  const before = busy(w, m);
  let next: World = { ...w, running: { ...w.running, [name]: list.filter((_, i) => i !== idx) } };
  if (before > 0 && busy(next, m) === 0) {
    // 대기 중 자세 = 기본 상태. summoned·done·reject 는 until 까지 유지
    if (next.managers[m].body === "working") next = setBody(next, m, "idle", now, null);
    next = enqueueBowRequest(next, m, now);
  }
  return next;
}

function onEvent(w: World, event: AgentEvent, now: number): World {
  if (w.seen.includes(event.id)) return w;
  let next = markSeen(w, event.id);
  switch (event.type) {
    case "agent_start": next = onAgentStart(next, event, now); break;
    case "agent_end": next = onAgentEnd(next, event, now); break;
    // agent_dispatch·agent_message 는 무시. task_end 는 Task 7
    default: break;
  }
  return next;
}

export function reduce(w: World, i: WorldInput): World {
  let next: World;
  switch (i.kind) {
    case "event": next = onEvent(w, i.event, i.now); break;
    // tick·visibility·connection·mock 은 Task 7
    default: next = w; break;
  }
  return assignCarpet(next, i.now);
}
