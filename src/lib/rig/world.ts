// ── 매니저 월드 리듀서 (스펙 §5.3) ────────────────────────────────────────────
// 순수 함수. reduce 는 입력 월드를 바꾸지 않고 바뀐 부분만 복사한 새 월드를 돌려준다.
// Task 6: 진행 수 집계·바쁨·불림·국궁 요청. Task 7: tick·카펫 배정·visibility·connection·mock.

import type { AgentEvent } from "@/types/events";
import { CHARACTERS, resolveAgentName } from "@/lib/characters";
import { ACTIVE_SAFETY_CAP_MS, DONE_MS, REJECT_MS, REPORT_MS, SEEN_IDS_CAP, STALE_BOW_MS, SUMMON_MS } from "./constants";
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

/** animate 기본값 = !hidden. 1회성 전이를 건너뛸 때는 false 를 넘긴다 */
function setBody(w: World, m: ManagerName, body: BodyState, now: number, until: number | null, animate = !w.hidden): World {
  return { ...w, managers: { ...w.managers, [m]: { body, since: now, until, animate } } };
}

/** 기본 상태 = busy>0 ? working : idle */
function baseBody(w: World, m: ManagerName): BodyState {
  return busy(w, m) > 0 ? "working" : "idle";
}

function settleToBase(w: World, m: ManagerName, now: number, animate = !w.hidden): World {
  return setBody(w, m, baseBody(w, m), now, null, animate);
}

/** 대기열에서 m 의 요청을 맨 뒤로 옮긴다(없으면 그대로) */
function moveRequestToBack(w: World, m: ManagerName): World {
  const req = w.carpet.queue.find((r) => r.name === m);
  if (!req) return w;
  return { ...w, carpet: { ...w.carpet, queue: [...w.carpet.queue.filter((r) => r.name !== m), req] } };
}

/**
 * 국궁 요청을 대기열에 넣는다.
 * - 숨김 중이면 넣지 않고 기본 상태만 반영(애니 없음)
 * - 같은 매니저 요청이 이미 있으면 합친다(1건 유지, requestedAt 은 최신으로)
 * - 그 매니저가 lastBower 면 맨 뒤로
 */
function enqueueBowRequest(w: World, m: ManagerName, now: number): World {
  if (w.hidden) return settleToBase(w, m, now, false);
  const queue = w.carpet.queue;
  const i = queue.findIndex((r) => r.name === m);
  const merged = i < 0
    ? [...queue, { name: m, requestedAt: now }]
    : queue.map((r, j) => (j === i ? { ...r, requestedAt: now } : r));
  const next: World = { ...w, carpet: { ...w.carpet, queue: merged } };
  return w.carpet.lastBower === m ? moveRequestToBack(next, m) : next;
}

function cancelBowRequest(w: World, m: ManagerName): World {
  if (!w.carpet.queue.some((r) => r.name === m)) return w;
  return { ...w, carpet: { ...w.carpet, queue: w.carpet.queue.filter((r) => r.name !== m) } };
}

/** 대기열을 전부 애니 없이 기본 상태로 접는다 */
function collapseQueue(w: World, now: number): World {
  let next: World = w;
  for (const r of w.carpet.queue) next = settleToBase(next, r.name, now, false);
  return { ...next, carpet: { ...next.carpet, queue: [] } };
}

/**
 * 카펫 배정. owner 가 비었고 대기열이 있으면 앞에서 꺼낸다.
 * 숨김 중이거나 요청이 STALE_BOW_MS 보다 오래됐으면 애니 없이 기본 상태만 반영하고 다음을 본다.
 * 아니면 report(until = now+REPORT_MS, animate) — summoned 중이어도 덮는다.
 */
function assignCarpet(w: World, now: number): World {
  let next = w;
  while (next.carpet.owner === null && next.carpet.queue.length > 0) {
    const [req, ...rest] = next.carpet.queue;
    next = { ...next, carpet: { ...next.carpet, queue: rest } };
    if (next.hidden || now - req.requestedAt > STALE_BOW_MS) {
      next = settleToBase(next, req.name, now, false);
      continue;
    }
    next = setBody(next, req.name, "report", now, now + REPORT_MS, true);
    next = { ...next, carpet: { ...next.carpet, owner: req.name } };
  }
  return next;
}

/** report 종료: 기본 상태로, owner 비움, lastBower 기록. 그 매니저의 다음 요청은 맨 뒤로 */
function endReport(w: World, m: ManagerName, now: number, animate = !w.hidden): World {
  let next = settleToBase(w, m, now, animate);
  next = { ...next, carpet: { ...next.carpet, owner: next.carpet.owner === m ? null : next.carpet.owner, lastBower: m } };
  return moveRequestToBack(next, m);
}

/** until 마감 처리 → 안전 상한 초과 진행 항목 제거 */
function onTick(w: World, now: number): World {
  let next = w;
  for (const m of MANAGER_NAMES) {
    const st = next.managers[m];
    if (st.until === null || st.until > now) continue;
    next = st.body === "report" ? endReport(next, m, now) : settleToBase(next, m, now);
  }
  const busyBefore = MANAGER_NAMES.map((m) => busy(next, m));
  let pruned = false;
  const running: World["running"] = {};
  for (const [name, list] of Object.entries(next.running)) {
    const kept = list.filter((e) => now - e.at < ACTIVE_SAFETY_CAP_MS); // nextDeadline(at+상한) 에 깬 tick 이 제거하도록 경계 포함
    if (kept.length !== list.length) pruned = true;
    running[name] = kept;
  }
  if (!pruned) return next;
  next = { ...next, running };
  MANAGER_NAMES.forEach((m, i) => {
    // 상한으로 0 이 되면 국궁 없이 기본 상태. summoned·report·done·reject 는 until 까지 둔다
    if (busyBefore[i] > 0 && busy(next, m) === 0 && next.managers[m].body === "working") {
      next = setBody(next, m, "idle", now, null);
    }
  });
  return next;
}

function onVisibility(w: World, hidden: boolean, now: number): World {
  let next: World = { ...w, hidden };
  next = collapseQueue(next, now);
  if (hidden) return next;
  // 숨김 중 rAF 가 멈춰 framer 이동과 until 이 어긋나므로 진행 중인 국궁도 애니 없이 끝낸다
  const owner = next.carpet.owner;
  if (owner !== null) next = endReport(next, owner, now, false);
  return onTick(next, now);
}

function onConnection(w: World, now: number): World {
  const managers = {} as Record<ManagerName, ManagerState>;
  for (const m of MANAGER_NAMES) managers[m] = { body: "idle", since: now, until: null, animate: false };
  return { ...w, managers, running: {}, carpet: { owner: null, queue: [], lastBower: null } };
}

/** mock done: name 이 있으면 그 매니저(report 중이면 무시), 없으면 report·summoned 가 아닌 전원 */
function mockDone(w: World, name: ManagerName | undefined, now: number): World {
  const targets = name !== undefined
    ? [name].filter((m) => w.managers[m].body !== "report")
    : MANAGER_NAMES.filter((m) => w.managers[m].body !== "report" && w.managers[m].body !== "summoned");
  let next = w;
  for (const m of targets) next = setBody(next, m, "done", now, now + DONE_MS);
  return next;
}

/** mock reject: reviewer-sunsin 만, report 중이 아닐 때 */
function mockReject(w: World, name: ManagerName | undefined, now: number): World {
  const m: ManagerName = "reviewer-sunsin";
  if (name !== undefined && name !== m) return w;
  if (w.managers[m].body === "report") return w;
  return setBody(w, m, "reject", now, now + REJECT_MS);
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

/** end 의 지울 항목 찾기. agentId 가 있으면 이름이 달라도(SubagentStop 에 agent_type 이 없어 "unknown" 등)
 *  실행 중인 다른 이름 아래에서 같은 agentId 를 찾는다 — 이름은 찾은 쪽을 따른다 */
function findEnding(w: World, event: AgentEvent): { name: string; idx: number } | null {
  const name = resolveAgentName(event.agentName);
  const list = w.running[name] ?? [];
  if (event.agentId === undefined) {
    if (!managerOf(name)) return null;
    const idx = list.findIndex((e) => e.key === null); // 추가 순서라 첫 항목이 가장 오래된 것
    return idx < 0 ? null : { name, idx };
  }
  const own = list.findIndex((e) => e.key === event.agentId);
  if (own >= 0 && managerOf(name)) return { name, idx: own };
  for (const [other, entries] of Object.entries(w.running)) {
    if (other === name || !managerOf(other)) continue;
    const idx = entries.findIndex((e) => e.key === event.agentId);
    if (idx >= 0) return { name: other, idx };
  }
  return null;
}

function onAgentEnd(w: World, event: AgentEvent, now: number): World {
  const found = findEnding(w, event);
  if (!found) return w; // 지울 항목 없음 → 국궁 없이 무시
  const { name, idx } = found;
  const m = managerOf(name)!;
  const list = w.running[name] ?? [];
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
    case "task_end": next = mockDone(next, undefined, now); break;
    // agent_dispatch·agent_message·task_start 는 무시
    default: break;
  }
  return next;
}

export function reduce(w: World, i: WorldInput): World {
  let next: World;
  switch (i.kind) {
    case "event": next = onEvent(w, i.event, i.now); break;
    case "tick": next = onTick(w, i.now); break;
    case "visibility": next = onVisibility(w, i.hidden, i.now); break;
    case "connection": next = onConnection(w, i.now); break;
    case "mock": next = i.action === "done" ? mockDone(w, i.name, i.now) : mockReject(w, i.name, i.now); break;
  }
  return assignCarpet(next, i.now);
}
