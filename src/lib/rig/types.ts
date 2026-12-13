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

// ── 매니저 리그 타입 — 파츠 그림 부분 (스펙 §5.2·§5.4) ────────────────────────
// Track B 의 postprocess.py 가 이 형식 그대로 rig JSON 을 쓴다.

export type RigGroup = "body" | "head" | "armFront" | "armBack" | "prop";
export type RigRole =
  | "eyes-open" | "eyes-closed" | "eyes-happy"
  | "mouth" | "mouth-open"
  | "scroll" | "seal" | "seal-mark"
  | "halo";

export interface RigPart { id: string; src: string; z: number; group: RigGroup; role?: RigRole }

export interface RigData {
  name: ManagerName;
  facing: "left" | "right";
  canvas: { w: number; h: number };
  display: { w: number; h: number };
  /** 캔버스 px, 원점 좌상단 */
  pivots: Record<RigGroup, [number, number]>;
  parts: RigPart[];
  /**
   * frameW/H = 캔버스 px, 표시 크기 = display. 포즈 1~12 만 담는다(포즈 0 = 대기 파츠).
   * idleHash = 시트를 만든 대기 합성본의 픽셀 해시(빌드 전용, 앱은 읽지 않음). postprocess.py parts 가
   * 새 합성본과 다르면 bow 를 null 로 내린다(rigkit.validate_rig 형식 검사와 짝).
   */
  bow: { src: string; frames: number; frameW: number; frameH: number; idleHash?: string } | null;
}
