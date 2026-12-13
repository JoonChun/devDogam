// ── 매니저 리그 타입 — 월드(리듀서) 부분 (스펙 §5.3) ──────────────────────────

import type { AgentEvent } from "@/types/events";

export type ManagerName = "planner-dojeon" | "implementer-yeongsil" | "reviewer-sunsin" | "ideator-yagyong";

export const MANAGER_NAMES: readonly ManagerName[] = [
  "planner-dojeon",
  "implementer-yeongsil",
  "reviewer-sunsin",
  "ideator-yagyong",
];

export type BodyState = "idle" | "summoned" | "working" | "report" | "done" | "reject";

export interface ManagerState { body: BodyState; since: number; until: number | null; animate: boolean }

/** key = agentId, 없으면 null(카운터 모드) */
export interface RunEntry { key: string | null; at: number }

export interface BowRequest { name: ManagerName; requestedAt: number }

export interface Scenario {
  name: string;
  description: string;
  steps: { at: number; type: "agent_start" | "agent_end" | "connection"; agentName?: string; agentId?: string }[];
}

export interface World {
  hidden: boolean;
  managers: Record<ManagerName, ManagerState>;
  /** 해석된 에이전트 이름별 진행 항목 */
  running: Record<string, RunEntry[]>;
  carpet: { owner: ManagerName | null; queue: BowRequest[]; lastBower: ManagerName | null };
  /** 최근 이벤트 id, 최대 SEEN_IDS_CAP */
  seen: string[];
}

export type WorldInput =
  | { kind: "event"; event: AgentEvent; now: number }
  | { kind: "tick"; now: number }
  | { kind: "visibility"; hidden: boolean; now: number }
  | { kind: "connection"; now: number }
  | { kind: "mock"; action: "done" | "reject"; name?: ManagerName; now: number };
