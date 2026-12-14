"use client";

// ── RiggedCharacter — SSR 이미지 스택 + CSS 루프 (스펙 §5.4·§5.6) ─────────────
// 파츠 <img> 를 SSR 단계에서 바로 출력하고, 상시 동작(숨쉬기·깜빡임)과 1회성 전이는
// 루트 data-state 에 걸린 CSS @keyframes 로만 낸다. framer-motion 은 쓰지 않는다.

import React, { useEffect } from "react";
import { CHARACTERS } from "@/lib/characters";
import { BLINK_PERIOD_S, BOW_FRAMES, DISPLAY_BOX } from "@/lib/rig/constants";
import type { BodyState, ManagerName, ManagerState, RigData } from "@/lib/rig/types";
import { RIGS } from "@/data/rigs";
import styles from "./RiggedCharacter.module.css";

export type FaceChannel = "rest" | "talk" | "happy";

export function faceOf(body: BodyState): FaceChannel {
  if (body === "done") return "happy";
  if (body === "summoned") return "talk";
  return "rest";
}

interface Props {
  name: ManagerName;
  state: ManagerState;
  /** 없으면 RIGS[name], 그것도 없으면 SVG 폴백 */
  rig?: RigData;
}

const pct = (v: number, total: number) => `${+((v / total) * 100).toFixed(4)}%`;

type RootStyle = React.CSSProperties & { "--blink": string; "--fw": string; "--dir": number };

export default function RiggedCharacter({ name, state, rig: rigProp }: Props) {
  const rig = rigProp ?? RIGS[name];
  // CSS 스트립 키프레임은 BOW_FRAMES(12) 프레임에 맞춰 짜여 있다. 다른 프레임 수의 시트는 잘못 넘어가므로
  // 쓰지 않고 파츠 그대로 둔다(빌드 쪽 validate_rig 도 12 를 강제한다).
  const bow = rig?.bow && rig.bow.frames === BOW_FRAMES ? rig.bow : null;
  const bowSrc = bow?.src;

  // 국궁 시트 미리 디코딩 — 마운트 effect 라 SSR 에서는 돌지 않는다
  useEffect(() => {
    if (!bowSrc) return;
    const img = new Image();
    img.src = bowSrc;
    img.decode().catch(() => {});
  }, [bowSrc]);

  const box = rig?.display ?? DISPLAY_BOX;
  const rootStyle: RootStyle = {
    width: box.w,
    height: box.h,
    "--blink": `${BLINK_PERIOD_S[name]}s`,
    "--fw": `${box.w}px`,
    // 화면 중앙을 향하는 쪽을 + 로 둔 회전 부호(scaleX(-1) 금지라 방향별로 각도 부호를 뒤집는다)
    "--dir": rig?.facing === "left" ? -1 : 1,
  };

  return (
    <div
      className={styles.root}
      role="img"
      aria-label={CHARACTERS[name]?.displayName ?? name}
      data-state={state.body}
      data-face={faceOf(state.body)}
      data-animate={state.animate}
      data-bow={bow !== null}
      style={rootStyle}
    >
      {rig ? (
        rig.parts.map(p => {
          const [px, py] = rig.pivots[p.group];
          return (
            // eslint-disable-next-line @next/next/no-img-element -- 정적 파츠 스택: SSR 고정 크기, 최적화 프록시 불필요
            <img
              key={p.id}
              className={styles.part}
              src={p.src}
              width={box.w}
              height={box.h}
              alt=""
              draggable={false}
              data-group={p.group}
              data-role={p.role}
              style={{ zIndex: p.z, transformOrigin: `${pct(px, rig.canvas.w)} ${pct(py, rig.canvas.h)}` }}
            />
          );
        })
      ) : (
        // eslint-disable-next-line @next/next/no-img-element -- 폴백 SVG 도 같은 박스로 SSR 출력
        <img
          className={styles.part}
          src={`/characters/${name}.svg`}
          width={DISPLAY_BOX.w}
          height={DISPLAY_BOX.h}
          alt=""
          draggable={false}
          data-group="body"
        />
      )}
      {rig && bow && (
        <div className={styles.sheet} aria-hidden="true">
          {/* eslint-disable-next-line @next/next/no-img-element -- 스프라이트 스트립, translateX 로 프레임 이동 */}
          <img
            className={styles.strip}
            src={bow.src}
            width={bow.frames * box.w}
            height={box.h}
            alt=""
            draggable={false}
            style={{ width: bow.frames * box.w, height: box.h }}
          />
        </div>
      )}
    </div>
  );
}
