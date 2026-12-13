// ── eventStore 단위 시험 ───────────────────────────────────────────────────────
// task_start → agent_start (매니저) → agent_start (도제) → agent_end → agent_message 흐름 검증

import { describe, it, expect, beforeEach, vi } from "vitest";
import { useEventStore, selectLatestMessages, selectActiveDojesByManager } from "./eventStore";
import { ACTIVE_SAFETY_CAP_MS } from "@/lib/rig/constants";

// Zustand store 는 모듈 싱글턴이므로 각 테스트 전 초기화
beforeEach(() => {
  useEventStore.getState().resetAll();
});

// ── 헬퍼: 최소 AgentEvent 생성 ────────────────────────────────────────────────
let seq = 0;
function makeEvent(
  type: Parameters<ReturnType<typeof useEventStore.getState>["addEvent"]>[0]["type"],
  agentName: string,
  extra: Partial<Parameters<ReturnType<typeof useEventStore.getState>["addEvent"]>[0]> = {}
) {
  seq++;
  return {
    id: `evt-${seq}`,
    timestamp: Date.now() + seq,
    type,
    agentName,
    taskId: "t-001",
    ...extra,
  } as const;
}

describe("eventStore — 기본 흐름", () => {
  it("task_start: currentTask 생성, title 설정", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king", { message: "BMI 계산기 추가하라" }));

    const { currentTask } = useEventStore.getState();
    expect(currentTask).not.toBeNull();
    expect(currentTask?.title).toBe("BMI 계산기 추가하라");
    expect(currentTask?.taskId).toBe("t-001");
    expect(currentTask?.events).toHaveLength(1);
  });

  it("agent_start (매니저): activeManagers에 추가됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_start", "planner-dojeon"));

    const { activeManagers, activeDojes } = useEventStore.getState();
    expect(activeManagers.has("planner-dojeon")).toBe(true);
    expect(activeDojes.size).toBe(0);
  });

  it("agent_start (도제): activeDojes에 추가, 소속 매니저도 activeManagers에 추가", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_start", "planning-hojo")); // parent: planner-dojeon

    const { activeManagers, activeDojes } = useEventStore.getState();
    expect(activeDojes.has("planning-hojo")).toBe(true);
    expect(activeManagers.has("planner-dojeon")).toBe(true); // 부모 매니저도 활성
  });

  it("agent_end (매니저): activeManagers에서 제거됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_start", "planner-dojeon"));
    addEvent(makeEvent("agent_end", "planner-dojeon"));

    const { activeManagers } = useEventStore.getState();
    expect(activeManagers.has("planner-dojeon")).toBe(false);
  });

  it("agent_end (도제): activeDojes에서 제거됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_start", "planning-hojo"));
    addEvent(makeEvent("agent_end", "planning-hojo"));

    const { activeDojes } = useEventStore.getState();
    expect(activeDojes.has("planning-hojo")).toBe(false);
  });

  it("agent_message: events에 쌓이고, currentTask.events에도 추가됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_message", "planner-dojeon", { message: "설계 완료" }));

    const state = useEventStore.getState();
    expect(state.events.filter((e) => e.type === "agent_message")).toHaveLength(1);
    expect(state.currentTask?.events.some((e) => e.type === "agent_message")).toBe(true);
  });

  it("task_end: currentTask.endedAt 설정됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    const endTs = Date.now() + 9999;
    addEvent({ ...makeEvent("task_end", "king"), timestamp: endTs });

    const { currentTask } = useEventStore.getState();
    expect(currentTask?.endedAt).toBe(endTs);
  });
});

describe("eventStore — events 200개 초과 시 앞 50개 drop", () => {
  it("201번째 이벤트 추가 시 총 개수 151개", () => {
    const { addEvent } = useEventStore.getState();

    for (let i = 0; i < 201; i++) {
      addEvent({
        id: `bulk-${i}`,
        timestamp: i,
        type: "agent_message",
        agentName: "planner-dojeon",
        taskId: "t-bulk",
        message: `메시지 ${i}`,
      });
    }

    const { events } = useEventStore.getState();
    expect(events.length).toBe(151); // 201 - 50 = 151
  });
});

describe("selectLatestMessages selector", () => {
  it("최신 5개 agent_message만 반환", () => {
    const { addEvent } = useEventStore.getState();

    for (let i = 0; i < 8; i++) {
      addEvent({
        id: `msg-${i}`,
        timestamp: i,
        type: "agent_message",
        agentName: "planner-dojeon",
        taskId: "t-sel",
        message: `메시지 ${i}`,
      });
    }

    const msgs = selectLatestMessages(useEventStore.getState(), 5);
    expect(msgs).toHaveLength(5);
    expect(msgs[4].message).toBe("메시지 7"); // 마지막 5개의 끝
  });
});

describe("selectActiveDojesByManager selector", () => {
  it("planner-dojeon 소속 도제만 반환", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king"));
    addEvent(makeEvent("agent_start", "planning-hojo"));   // parent: planner-dojeon
    addEvent(makeEvent("agent_start", "backend-gigwan"));  // parent: implementer-yeongsil

    const state = useEventStore.getState();
    const dojes = selectActiveDojesByManager(state, "planner-dojeon");
    expect(dojes).toContain("planning-hojo");
    expect(dojes).not.toContain("backend-gigwan");
  });
});

describe("eventStore — stale 도제 lazy cleanup (BACKLOG-J)", () => {
  it("30분(ACTIVE_SAFETY_CAP_MS) 경과 도제: activeDojes, dojeLastSeen 모두 제거됨", () => {
    vi.useFakeTimers();

    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king", { message: "임금 명령" }));
    // planning-hojo agent_start → dojeLastSeen 기록
    addEvent(makeEvent("agent_start", "planning-hojo"));

    // 30분 + 1초 경과
    vi.advanceTimersByTime(ACTIVE_SAFETY_CAP_MS + 1000);

    // 다음 addEvent 호출 시 lazy cleanup 실행
    addEvent(makeEvent("agent_message", "planner-dojeon", { message: "ping" }));

    const { activeDojes, dojeLastSeen } = useEventStore.getState();
    expect(activeDojes.size).toBe(0);
    expect(dojeLastSeen.size).toBe(0);

    vi.useRealTimers();
  });

  it("30분 미만 도제(5분 넘음): cleanup 제외, activeDojes에 잔류", () => {
    vi.useFakeTimers();

    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("task_start", "king", { message: "임금 명령" }));
    // planning-hojo agent_start → dojeLastSeen 기록
    addEvent(makeEvent("agent_start", "planning-hojo"));

    // 29분 59초 경과 (임계값 미만, 예전 5분 기준은 넘음)
    vi.advanceTimersByTime(ACTIVE_SAFETY_CAP_MS - 1000);

    // cleanup trigger
    addEvent(makeEvent("agent_message", "planner-dojeon", { message: "ping" }));

    const { activeDojes } = useEventStore.getState();
    expect(activeDojes.has("planning-hojo")).toBe(true);

    vi.useRealTimers();
  });
});

describe("eventStore — 기본 서브에이전트 별칭", () => {
  it("Plan 에이전트가 시작하면 정도전이 점등되고, 끝나면 소등됨", () => {
    const { addEvent } = useEventStore.getState();

    addEvent(makeEvent("agent_start", "Plan"));
    expect(useEventStore.getState().activeManagers.has("planner-dojeon")).toBe(true);
    expect(useEventStore.getState().events.at(-1)?.agentName).toBe("planner-dojeon");

    addEvent(makeEvent("agent_end", "Plan"));
    expect(useEventStore.getState().activeManagers.has("planner-dojeon")).toBe(false);
  });

  it("Explore 에이전트는 도제(제자)로 점등됨", () => {
    const { addEvent } = useEventStore.getState();
    addEvent(makeEvent("agent_start", "Explore"));
    expect(useEventStore.getState().activeDojes.has("research-jeja")).toBe(true);
  });
});

describe("eventStore — 월드 드라이버용 필드 (Task 8)", () => {
  it("lastEvent: addEvent 마다 해석된 이벤트로 새로 설정 (Explore → research-jeja)", () => {
    const { addEvent } = useEventStore.getState();
    expect(useEventStore.getState().lastEvent).toBeNull();
    addEvent(makeEvent("agent_start", "Explore", { agentId: "x1" }));
    const first = useEventStore.getState().lastEvent;
    expect(first?.agentName).toBe("research-jeja");
    expect(first?.agentId).toBe("x1");
    addEvent(makeEvent("agent_end", "Explore", { agentId: "x1" }));
    const second = useEventStore.getState().lastEvent;
    expect(second).not.toBe(first);
    expect(second?.type).toBe("agent_end");
    expect(second?.agentName).toBe("research-jeja");
  });

  it("connectionEpoch: setConnected(true) 마다 +1, false 는 그대로", () => {
    const { setConnected } = useEventStore.getState();
    expect(useEventStore.getState().connectionEpoch).toBe(0);
    setConnected(true);
    expect(useEventStore.getState().connectionEpoch).toBe(1);
    setConnected(false);
    expect(useEventStore.getState().connectionEpoch).toBe(1);
    setConnected(true);
    setConnected(true);
    expect(useEventStore.getState().connectionEpoch).toBe(3);
    expect(useEventStore.getState().isConnected).toBe(true);
  });

  it("resetActive: activeManagers·activeDojes·dojeLastSeen 비움, events·lastEvent 는 유지", () => {
    const { addEvent } = useEventStore.getState();
    addEvent(makeEvent("agent_start", "planner-dojeon"));
    addEvent(makeEvent("agent_start", "planning-hojo"));
    expect(useEventStore.getState().activeManagers.size).toBeGreaterThan(0);
    expect(useEventStore.getState().activeDojes.size).toBeGreaterThan(0);
    useEventStore.getState().resetActive();
    const s = useEventStore.getState();
    expect(s.activeManagers.size).toBe(0);
    expect(s.activeDojes.size).toBe(0);
    expect(s.dojeLastSeen.size).toBe(0);
    expect(s.events).toHaveLength(2);
    expect(s.lastEvent?.agentName).toBe("planning-hojo");
  });
});
