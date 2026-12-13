import React from "react";
import { AnimatePresence, motion, type TargetAndTransition } from "framer-motion";
import { CHARACTERS } from "@/lib/characters";
import { DISPLAY_BOX, REPORT_MS, CARPET_IN_MS, CARPET_OUT_MS } from "@/lib/rig/constants";
import { LABEL_H, carpetTarget, type Slot } from "@/lib/rig/layout";
import type { ManagerState } from "@/lib/rig/types";
import RiggedCharacter from "./RiggedCharacter";
import DojeCharacter from "./DojeCharacter";
import ChatBubble from "@/components/chat/ChatBubble";
import styles from "./ManagerCharacter.module.css";

interface Props {
  slot: Slot;
  state: ManagerState;
  /** 자기 진행 수 + 휘하 도제 진행 수 */
  busy: number;
  /** 진행 중인 휘하 도제(월드에서 파생) */
  dojes: string[];
  message?: string;
  /** 어전 섹션 크기(px) — 카펫 이동량 계산용 */
  section: { w: number; h: number };
}

/** 부채꼴 X 오프셋 계산 — n명 균등 배치 */
function getDojeOffsets(count: number): number[] {
  if (count === 0) return [];
  if (count === 1) return [0];
  if (count === 2) return [-36, 36];
  if (count === 3) return [-48, 0, 48];
  // n >= 4: 균등
  const span = 96;
  const step = span / (count - 1);
  return Array.from({ length: count }, (_, i) => -span / 2 + step * i);
}

const box = DISPLAY_BOX;
/** 접지 타원 크기 */
const ELLIPSE_W = 0.7 * box.w;
const ELLIPSE_H = 0.16 * box.w;
/** 카펫 도착·출발 시각 비율 (2.4s 타임라인) */
const T_ARRIVE = CARPET_IN_MS / REPORT_MS;
const T_LEAVE = (REPORT_MS - CARPET_OUT_MS) / REPORT_MS;

/** 바깥 motion.div 는 카펫 이동(x/y)만 맡는다. 몸 동작은 RiggedCharacter 의 CSS 몫 */
function moveTarget(state: ManagerState, dx: number, dy: number): TargetAndTransition {
  if (state.body === "report" && state.animate) {
    return {
      x: [0, dx, dx, 0],
      y: [0, dy, dy, 0],
      transition: { duration: REPORT_MS / 1000, times: [0, T_ARRIVE, T_LEAVE, 1], ease: "easeInOut" },
    };
  }
  return { x: 0, y: 0 };
}

export default function ManagerCharacter({ slot, state, busy, dojes, message, section }: Props) {
  const character = CHARACTERS[slot.name];
  if (!character || !character.manager) return null;

  const { side } = slot;
  const report = state.body === "report";
  const { dx, dy } = carpetTarget(slot, box, section);
  const offsets = getDojeOffsets(dojes.length);
  // report 는 매번 since 가 바뀐다 → 다시 마운트해 CSS·framer 타임라인을 처음부터 재생
  const replayKey = report ? `report-${state.since}` : "rest";

  return (
    <motion.div
      key={replayKey}
      className="relative flex flex-col items-center"
      style={{ width: box.w, height: box.h }}
      initial={{ x: 0, y: 0 }}
      animate={moveTarget(state, dx, dy)}
    >
      {/* 말풍선 — 머리 위 absolute. report 중에는 국궁 멈춤 구간에만 보인다 */}
      {message && (
        <div
          className={styles.bubble}
          data-phase={report ? "report" : undefined}
          data-animate={state.animate}
          style={{
            position: "absolute",
            bottom: "calc(100% + 8px)",
            left: "50%",
            transform: "translateX(-50%)",
            zIndex: 30,
            maxWidth: "140px",
          }}
        >
          <ChatBubble agentName={slot.name} message={message} side={side === "right" ? "right" : "left"} />
        </div>
      )}

      {/* 캐릭터 박스 128×128 + 발밑 접지 타원 2개 */}
      <div
        className="relative"
        style={{ width: box.w, height: box.h }}
        aria-label={`${character.displayName} ${busy > 0 ? "활성" : "대기"}`}
      >
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            left: "50%",
            bottom: -ELLIPSE_H / 2,
            width: ELLIPSE_W,
            height: ELLIPSE_H,
            transform: "translateX(-50%)",
            borderRadius: "50%",
            backgroundColor: "#1d1611",
            opacity: 0.12,
            zIndex: 0,
          }}
        />
        <div
          aria-hidden="true"
          data-testid="busy-ellipse"
          style={{
            position: "absolute",
            left: "50%",
            bottom: -ELLIPSE_H / 2,
            width: ELLIPSE_W,
            height: ELLIPSE_H,
            transform: "translateX(-50%)",
            borderRadius: "50%",
            backgroundColor: character.hex,
            opacity: busy > 0 ? 0.35 : 0,
            transition: "opacity .6s",
            zIndex: 1,
          }}
        />
        <div style={{ position: "relative", zIndex: 2 }}>
          <RiggedCharacter key={replayKey} name={slot.name} state={state} />
        </div>
      </div>

      {/* 이름 라벨 — 박스 아래 absolute(래퍼 높이 = 박스 128px) */}
      <span
        className="text-sm whitespace-nowrap"
        style={{
          position: "absolute",
          top: "100%",
          left: "50%",
          transform: "translateX(-50%)",
          height: LABEL_H,
          lineHeight: `${LABEL_H}px`,
          color: "#F4ECD8",
          fontFamily: "var(--font-serif)",
          zIndex: 6,
        }}
      >
        {character.emoji} {character.displayName}
      </span>

      {/* 도제 클러스터 — 이름 라벨 바로 아래. AnimatePresence 로 등장·퇴장 motion */}
      <AnimatePresence>
        {dojes.map((dojeKey, idx) => (
          <motion.div
            key={dojeKey}
            className="absolute"
            style={{
              top: `calc(100% + ${LABEL_H - 8}px)`,
              left: "50%",
              transform: `translateX(calc(-50% + ${offsets[idx]}px))`,
              zIndex: 5,
            }}
            aria-label={`${CHARACTERS[dojeKey]?.displayName ?? dojeKey} 도제`}
          >
            <DojeCharacter agentName={dojeKey} side={side} />
          </motion.div>
        ))}
      </AnimatePresence>
    </motion.div>
  );
}
