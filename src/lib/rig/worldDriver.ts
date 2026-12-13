// ── 월드 드라이버 (Task 8) ────────────────────────────────────────────────────
// 이벤트·연결·가시성·마감 타이머를 월드 리듀서 입력으로 바꾼다.
// React·DOM 을 import 하지 않는다(node 단위 시험용). 실제 연결은 useWorldDriver.

import type { AgentEvent } from "@/types/events";
import type { World, WorldInput } from "./types";
import { nextDeadline } from "./world";

export interface WorldDriverDeps {
  now(): number;
  dispatch(i: WorldInput): void;
  getWorld(): World;
  subscribeWorld(cb: () => void): () => void;
  subscribeEvent(cb: (e: AgentEvent) => void): () => void;      // addEvent 1회당 1번
  subscribeConnectionOpen(cb: () => void): () => void;           // epoch 증가마다
  isHidden(): boolean;
  subscribeVisibility(cb: () => void): () => void;
  setTimer(fn: () => void, ms: number): unknown;
  clearTimer(h: unknown): void;
  resetActive(): void;
}

/** 드라이버를 시작하고 정리 함수를 돌려준다. 마감 타이머는 언제나 최대 1개 */
export function startWorldDriver(deps: WorldDriverDeps): () => void {
  let stopped = false;
  let timer: { h: unknown } | null = null;

  const clear = () => {
    if (timer !== null) {
      deps.clearTimer(timer.h);
      timer = null;
    }
  };

  const arm = () => {
    clear();
    if (stopped) return;
    const deadline = nextDeadline(deps.getWorld());
    if (deadline === null) return;
    timer = { h: deps.setTimer(onTimer, Math.max(0, deadline - deps.now())) };
  };

  function onTimer() {
    timer = null;
    if (stopped) return;
    deps.dispatch({ kind: "tick", now: deps.now() });
    // 월드가 안 바뀌었어도(일찍 깸) 다시 건다. 바뀌었으면 구독에서 이미 걸렸고 여기서 같은 값으로 교체
    arm();
  }

  const guard = <A extends unknown[]>(fn: (...a: A) => void) => (...a: A) => { if (!stopped) fn(...a); };

  const unsubs = [
    deps.subscribeWorld(guard(arm)),
    deps.subscribeEvent(guard((event: AgentEvent) => deps.dispatch({ kind: "event", event, now: deps.now() }))),
    deps.subscribeConnectionOpen(guard(() => {
      deps.resetActive();
      deps.dispatch({ kind: "connection", now: deps.now() });
    })),
    deps.subscribeVisibility(guard(() => deps.dispatch({ kind: "visibility", hidden: deps.isHidden(), now: deps.now() }))),
  ];

  deps.dispatch({ kind: "visibility", hidden: deps.isHidden(), now: deps.now() });
  arm();

  return () => {
    if (stopped) return;
    stopped = true;
    clear();
    for (const u of unsubs) u();
  };
}
