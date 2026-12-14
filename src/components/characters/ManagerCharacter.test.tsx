// ── ManagerCharacter 말풍선 자리 (Task 19) ───────────────────────────────────
// reduced motion 이면 카펫 이동이 없어 제자리에서 국궁한다. 국궁 말풍선(카펫 자리 기준 좌표)을 그대로 쓰면
// 섹션 밖으로 나가므로(1280×800 실측 x -35~65) 제자리 말풍선으로 보여야 한다.

import { describe, expect, it } from "vitest";
import { renderToString } from "react-dom/server";
import { MotionConfig } from "framer-motion";
import { MANAGER_SLOTS } from "@/lib/rig/layout";
import type { ManagerState } from "@/lib/rig/types";
import ManagerCharacter from "./ManagerCharacter";

const slot = MANAGER_SLOTS.find((s) => s.name === "ideator-yagyong")!;
const report: ManagerState = { body: "report", since: 1, until: null, animate: true };
const section = { w: 1280, h: 632 };

const render = (reducedMotion: "always" | "never") =>
  renderToString(
    <MotionConfig reducedMotion={reducedMotion}>
      <ManagerCharacter slot={slot} state={report} busy={0} dojes={[]} message="작업을 마쳤습니다." section={section} />
    </MotionConfig>,
  );

describe("ManagerCharacter 국궁 말풍선", () => {
  it("움직임 허용: 카펫 자리 기준 국궁 말풍선(data-phase=report)", () => {
    const html = render("never");
    expect(html).toContain('data-phase="report"');
    expect(html).toContain("작업을 마쳤습니다.");
  });

  it("reduced motion: 국궁 말풍선 대신 머리 위 제자리 말풍선", () => {
    const html = render("always");
    expect(html).not.toContain('data-phase="report"');
    expect(html).toContain("작업을 마쳤습니다.");
    expect(html).toContain("bottom:calc(100% + 8px)");
  });
});
