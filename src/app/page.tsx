"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { MotionConfig, useReducedMotion } from "framer-motion";
import TaskScroll from "@/components/scroll/TaskScroll";
import ManagerCharacter from "@/components/characters/ManagerCharacter";
import KingCharacter from "@/components/characters/KingCharacter";
import IlwolObongdo from "@/components/background/IlwolObongdo";
import KingInput from "@/components/input/KingInput";
import { useEventStore } from "@/stores/eventStore";
import { useWorldStore } from "@/stores/worldStore";
import { useWorldDriver } from "@/lib/rig/useWorldDriver";
import { busy, activeDojes } from "@/lib/rig/world";
import { MANAGER_SLOTS, managerZ, restBubbleBlocked, stageOf } from "@/lib/rig/layout";
import { DISPLAY_BOX } from "@/lib/rig/constants";
import { CHARACTERS } from "@/lib/characters";
import { createEventStream } from "@/lib/eventStream";
import { deriveManagerBubbles } from "@/lib/managerBubbles";

/** 단청 오방색 — 화공 variant A 균등 5등분 */
const DANCHEONG_COLORS = [
  { name: "청", hex: "#2C5F8D" },
  { name: "적", hex: "#D94F2B" },
  { name: "황", hex: "#C9A84C" },
  { name: "백", hex: "#E8DCC8" },
  { name: "흑", hex: "#2D2926" },
] as const;

/** 말풍선 폴백 — 이벤트 없을 때 말풍선 숨김 (idle 시 조용한 어전) */

/** 매니저 4인 어전 도열 좌표 → @/lib/rig/layout MANAGER_SLOTS (발 끝 기준 translate(-50%,-100%)) */

/** SSR·첫 렌더 기본 섹션 크기 — 마운트 뒤 ResizeObserver 실측값으로 바뀐다 */
const DEFAULT_SECTION = { w: 1280, h: 640 };

// BUBBLE_EVENT_TYPES, synthesizeBubbleMessage → @/lib/managerBubbles 로 분리됨

export default function Page() {
  // ── M2.2 SSE 연결 (eventStream 클라이언트 래퍼) ───────────────────────────
  useEffect(() => {
    const addEvent = useEventStore.getState().addEvent;
    const setConnected = useEventStore.getState().setConnected;
    const cleanup = createEventStream(addEvent, setConnected);
    return cleanup;
  }, []);

  // ── 매니저 월드 구동 (리듀서 입력: 이벤트·tick·visibility·connection) ──────────
  useWorldDriver();
  const world = useWorldStore((s) => s.world);

  // ── 어전 섹션 크기 실측 (카펫 이동량 비례) ────────────────────────────────────
  const sectionRef = useRef<HTMLElement>(null);
  const [section, setSection] = useState(DEFAULT_SECTION);
  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    const measure = () => {
      const r = el.getBoundingClientRect();
      if (r.width > 0 && r.height > 0) {
        setSection((prev) => (prev.w === r.width && prev.h === r.height ? prev : { w: r.width, h: r.height }));
      }
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // ── store 구독 ─────────────────────────────────────────────────────────────
  const currentTask = useEventStore((s) => s.currentTask);
  const isConnected = useEventStore((s) => s.isConnected);
  // 결함 수정: selector를 store에서 직접 쓰면 매 호출마다 새 배열을 반환해
  // useSyncExternalStore가 무한 루프 의심함.
  // → events 배열만 구독하고 useMemo로 derived 계산.
  // 또한 훅이 agent_message를 emit하지 않으므로 라이프사이클 이벤트도
  // 합성 메시지로 말풍선화 (Phase 2 transcript 파싱 전까지 임시).
  const events = useEventStore((s) => s.events);

  /** 매니저별 가장 최근 말풍선 메시지 1개 */
  const managerBubbles = useMemo(() => deriveManagerBubbles(events), [events]);

  // 훅이 task_start를 emit하지 않으므로 currentTask?.title 은 항상 null.
  // → 월드의 매니저 바쁨(busy) 상태로 합성 제목 도출.
  // (진짜 user prompt 텍스트는 Phase 2의 UserPromptSubmit 훅으로 대체 예정)
  const busyByManager = MANAGER_SLOTS.map((slot) => busy(world, slot.name));
  /** 지금 카펫에서 국궁 중인 매니저(대기열이라 한 번에 1명). reduced motion 이면 제자리 국궁이라 없음 */
  const reducedMotion = useReducedMotion() === true;
  const reporter = reducedMotion
    ? undefined
    : MANAGER_SLOTS.find((slot) => world.managers[slot.name].body === "report");
  const isActive = busyByManager.some((b) => b > 0);
  /** 캐릭터 층 설계 크기 — 좁은 섹션은 STAGE_MIN_W 로 배치하고 scale 로 줄인다(겹침·잘림 방지) */
  const stage = stageOf(section);
  const taskTitle =
    currentTask?.title ??
    (isActive ? "사건 진행 중…" : "대기 중");
  // currentTask 이벤트 수를 진행 단계로 임시 표시 (M2.x에서 step 구조화 예정)
  // currentTask 없을 때는 활성 에이전트 수로 대체
  const activeCount = busyByManager.reduce((sum, b) => sum + b, 0);
  const taskStep =
    currentTask != null && currentTask.events.length > 0
      ? { current: currentTask.events.length, total: currentTask.events.length }
      : isActive
        ? { current: activeCount, total: activeCount }
        : undefined;

  return (
    <main
      className="flex flex-col h-screen overflow-hidden"
      style={{ backgroundColor: "var(--bg-hanji)" }}
    >
      <MotionConfig reducedMotion="user">
      {/* ── 단청 오방색 상단 바 ── */}
      <header className="relative h-12 flex shrink-0" role="banner">
        {/* 오방색 5등분 */}
        {DANCHEONG_COLORS.map((c) => (
          <div
            key={c.name}
            className="flex-1"
            style={{ backgroundColor: c.hex }}
            aria-hidden="true"
          />
        ))}

        {/* 한자 타이틀 — absolute 오버레이 */}
        <div className="absolute inset-0 flex items-center justify-between px-4 pointer-events-none">
          <h1
            className="text-base font-bold leading-none drop-shadow"
            style={{
              color: "#FFFFFF",
              fontFamily: "var(--font-serif)",
              textShadow: "0 1px 4px rgba(0,0,0,0.7)",
            }}
          >
            개발도감(開發都監)
          </h1>

          {/* 연결 상태 표시 */}
          <span
            className="text-xs flex items-center gap-1"
            style={{
              color: "#E0E0E0",
              textShadow: "0 1px 3px rgba(0,0,0,0.8)",
            }}
            aria-label={isConnected ? "연결 상태: 실시간" : "연결 상태: 끊김"}
          >
            <span
              className="inline-block w-2 h-2 rounded-full"
              style={{
                backgroundColor: isConnected ? "#22C55E" : "#9CA3AF",
              }}
              aria-hidden="true"
            />
            {isConnected ? "실시간" : "끊김"}
          </span>
        </div>
      </header>

      {/* ── 두루마리 (TaskScroll) ── */}
      <TaskScroll
        title={taskTitle}
        step={taskStep}
      />

      {/* ── 어전 도열 ── */}
      <section
        ref={sectionRef}
        className="flex-1 relative overflow-hidden"
        aria-label="어전 도열 — 임금과 매니저 4인"
      >
        {/* 일월오봉도 배경 (z:0) */}
        <IlwolObongdo />

        {/* 캐릭터 층 — 섹션이 좁거나 낮으면 설계 크기(stage)로 배치하고 왼쪽 위 기준으로 축소.
            배경 단상은 같은 비율로 맞물린다(layout.stageOf). scale 1 이면 섹션을 % 로 꽉 채워
            SSR·첫 렌더(실측 전)에도 % 배치가 실제 섹션을 따른다. */}
        <div
          className="absolute left-0 top-0"
          style={
            stage.scale === 1
              ? { width: "100%", height: "100%" }
              : { width: stage.w, height: stage.h, transform: `scale(${stage.scale})`, transformOrigin: "0 0" }
          }
        >
        {/* 임금 (z:20) — v2.2: top 45%, 옥좌 단상 윗면(SVG y≈240~280) 정합, translate(-50%,-100%) */}
        <div
          className="absolute"
          style={{ left: "50%", top: "45%", transform: "translate(-50%, -100%)", zIndex: 20 }}
        >
          <KingCharacter
            message={managerBubbles["king"]}
            isActive={isActive}
          />
        </div>

        {/* 매니저 4인 — 뒷줄 z10, 앞줄 z12, 국궁 중 z25 */}
        {MANAGER_SLOTS.map((slot, i) => {
          const state = world.managers[slot.name];
          // 국궁 말풍선과 같은 자리에 오는 제자리 말풍선은 국궁 동안만 숨긴다(layout.restBubbleBlocked)
          const hideBubble = restBubbleBlocked(slot, reporter, DISPLAY_BOX, stage);
          return (
            <div
              key={slot.name}
              className="absolute"
              style={{
                left: `${+(slot.left * 100).toFixed(2)}%`,
                top: `${+(slot.top * 100).toFixed(2)}%`,
                transform: "translate(-50%, -100%)",
                zIndex: managerZ(slot, state.body),
              }}
            >
              <ManagerCharacter
                slot={slot}
                state={state}
                busy={busyByManager[i]}
                dojes={activeDojes(world, slot.name)}
                message={hideBubble ? undefined : managerBubbles[slot.name]}
                section={stage}
              />
            </div>
          );
        })}
        </div>

        {/* 숨김 aria-live — 스크린리더 말풍선 전달 */}
        <div className="sr-only" aria-live="polite">
          {Object.entries(managerBubbles).map(([name, msg]) => (
            <div key={name}>
              {CHARACTERS[name]?.displayName ?? name}: {msg}
            </div>
          ))}
        </div>
      </section>

      {/* ── 임금 입력창 ── */}
      <KingInput />
      </MotionConfig>
    </main>
  );
}
