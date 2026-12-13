import React from "react";
import { AnimatePresence, motion, useReducedMotionConfig, type TargetAndTransition } from "framer-motion";
import { CHARACTERS } from "@/lib/characters";
import { DISPLAY_BOX, REPORT_MS, CARPET_IN_MS, CARPET_OUT_MS } from "@/lib/rig/constants";
import { LABEL_H, LABEL_PILL_BG, REPORT_BUBBLE, carpetTarget, dojeCluster, reportBubbleRect, type Slot } from "@/lib/rig/layout";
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
  /** 캐릭터 층 설계 크기(px, layout.stageOf) — 카펫 이동량·도제·말풍선 배치용 */
  section: { w: number; h: number };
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
  // reduced motion 이면 framer 가 카펫 이동을 건너뛰어 제자리에서 국궁(정지 파츠)한다.
  // 그때 국궁 말풍선(카펫 자리 기준 좌표)은 섹션 밖으로 나가므로 제자리 말풍선으로 보인다.
  const reducedMotion = useReducedMotionConfig() === true;
  const character = CHARACTERS[slot.name];
  if (!character || !character.manager) return null;

  const { side } = slot;
  const report = state.body === "report";
  const onCarpet = report && !reducedMotion;
  const { dx, dy } = carpetTarget(slot, box, section);
  const cluster = dojeCluster(slot, dojes.length, box, section);
  const bubble = reportBubbleRect(slot, box, section);
  // report 는 매번 since 가 바뀐다 → 안쪽 이동 div·RiggedCharacter·국궁 말풍선만 다시 마운트해
  // CSS·framer 타임라인을 처음부터 재생한다. 도제 클러스터·평소 말풍선은 그대로 둔다.
  const replayKey = report ? `report-${state.since}` : "rest";

  return (
    <div className="relative" style={{ width: box.w, height: box.h }}>
      {/* 평소 말풍선 — 머리 위 absolute(제자리) */}
      {message && !onCarpet && (
        <div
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

      {/* 카펫 이동(x/y)만 맡는 안쪽 div. 몸 동작은 RiggedCharacter 의 CSS 몫 */}
      <motion.div
        key={replayKey}
        style={{ position: "absolute", inset: 0, zIndex: 10 }}
        initial={{ x: 0, y: 0 }}
        animate={moveTarget(state, dx, dy)}
      >
        {/* 국궁 말풍선 — 임금 열 반대쪽(단상 막대 밖). 멈춤 구간(+1100~1500ms)에만 보인다 */}
        {message && onCarpet && (
          <div
            className={styles.bubble}
            data-phase="report"
            data-animate={state.animate}
            style={{
              position: "absolute",
              // reportBubbleRect: 임금 열 반대쪽, 박스·단상 막대를 비키고 뒷줄 머리보다 위
              top: bubble.y0 + box.h,
              ...(side === "left" ? { right: box.w / 2 - bubble.x1 } : { left: bubble.x0 + box.w / 2 }),
              width: "max-content",
              maxWidth: REPORT_BUBBLE.w,
              zIndex: 30,
            }}
          >
            <ChatBubble agentName={slot.name} message={message} side={side === "left" ? "right" : "left"} />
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
            padding: "0 6px",
            borderRadius: 6,
            // 반투명 한지 알약 — 붉은 카펫(국궁 중)·벽 어디서나 먹 글씨 대비 ≥ 4.5 (layout.test)
            backgroundColor: LABEL_PILL_BG,
            color: "var(--color-ink)",
            fontFamily: "var(--font-serif)",
          }}
        >
          {character.emoji} {character.displayName}
        </span>
      </motion.div>

      {/* 도제 클러스터 — 제자리에 남는다. 뒷줄은 라벨 아래 한 줄, 앞줄은 박스 옆 열(dojeCluster) */}
      <AnimatePresence>
        {dojes.map((dojeKey, idx) => (
          <div
            key={dojeKey}
            className="absolute"
            style={{
              top: `calc(100% + ${cluster[idx].top}px)`,
              left: `calc(50% + ${cluster[idx].cx}px)`,
              transform: "translateX(-50%)",
              // 박스(128) 밖으로 나가는 absolute 라 폭을 내용에 맞춘다(안 그러면 img max-width 로 줄어든다)
              width: "max-content",
              zIndex: 5,
            }}
            aria-label={`${CHARACTERS[dojeKey]?.displayName ?? dojeKey} 도제`}
          >
            <DojeCharacter agentName={dojeKey} side={side} />
          </div>
        ))}
      </AnimatePresence>
    </div>
  );
}
