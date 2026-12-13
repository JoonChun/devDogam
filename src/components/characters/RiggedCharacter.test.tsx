// ── RiggedCharacter 단위 시험 (Task 9) ───────────────────────────────────────
// SSR 이미지 스택 + CSS 루프 (스펙 §5.4·§5.6). node 환경에서 renderToString 으로 확인한다.

import { describe, it, expect, vi } from "vitest";
import { readFileSync } from "fs";
import { resolve } from "path";
import { renderToString } from "react-dom/server";
import type { ManagerState, RigData } from "@/lib/rig/types";
import { RIGS } from "@/data/rigs";
import fixtureJson from "./__fixtures__/rig.fixture.json";
import RiggedCharacter from "./RiggedCharacter";

// RIGS 를 고칠 수 있는 사본으로 바꾼다 — 폴백 테스트가 실제 매니저의 rig 유무에 기대지 않고,
// 그 테스트 안에서만 rig 을 명시적으로 빼서 폴백 경로를 연다(정약용 rig 이 생긴 Task 17 부터)
vi.mock("@/data/rigs", async importOriginal => {
  const real = await importOriginal<typeof import("@/data/rigs")>();
  return { RIGS: { ...real.RIGS } };
});

const fixture = fixtureJson as RigData;
const st = (body: ManagerState["body"], animate = true): ManagerState => ({ body, since: 0, until: null, animate });
const idle = st("idle");

const css = readFileSync(resolve(__dirname, "RiggedCharacter.module.css"), "utf8");
/** 주석을 빼고 `선택자 { 본문 }` 규칙 목록으로 나눈다(@media·@keyframes 안쪽 규칙도 평탄하게 나온다) */
const rules = (() => {
  const src = css.replace(/\/\*[\s\S]*?\*\//g, "");
  const out: { sel: string; body: string }[] = [];
  const re = /([^{}]+)\{([^{}]*)\}/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(src))) out.push({ sel: m[1].trim(), body: m[2] });
  return out;
})();
const animationDecls = (body: string) => body.match(/(^|[;\s])animation\s*:[^;]*/g) ?? [];

describe("RiggedCharacter — 마크업", () => {
  it("rig 이 있으면 파츠 수만큼 img(+시트 1), 박스 128×128, zIndex·transformOrigin", () => {
    const html = renderToString(<RiggedCharacter name="planner-dojeon" state={idle} rig={fixture} />);
    expect(html.match(/<img/g)).toHaveLength(fixture.parts.length + 1);
    expect(html).toContain('data-state="idle"');
    expect(html).toMatch(/width:128px;height:128px/);
    expect(html).toContain("transform-origin:50% 25%");
    expect(html).toContain("z-index:10");
    expect(html).toContain('role="img"');
    expect(html).toContain('aria-label="정도전"');
    expect(html).toContain("--blink:4.3s");
    expect(html).toContain("--fw:128px");
    expect(html).toContain('data-role="eyes-closed"');
    expect(html).toContain('data-group="armFront"');
    expect(html).toContain('draggable="false"');
  });

  it("시트 스트립 폭 = frames × display.w", () => {
    const html = renderToString(<RiggedCharacter name="planner-dojeon" state={st("report")} rig={fixture} />);
    expect(html).toContain('src="/rigs/planner-dojeon/bow.webp"');
    expect(html).toMatch(/width="1536"/);
  });

  it("rig 이 없으면 같은 박스의 SVG 폴백", () => {
    // 실제 rig 이 있어도 이 테스트에서만 RIGS 에서 빼서(명시적으로 rig 없음) 폴백 경로를 연다
    const saved = RIGS["ideator-yagyong"];
    delete RIGS["ideator-yagyong"];
    let html: string;
    try {
      html = renderToString(<RiggedCharacter name="ideator-yagyong" state={idle} />);
    } finally {
      if (saved) RIGS["ideator-yagyong"] = saved;
    }
    expect(html.match(/<img/g)).toHaveLength(1);
    expect(html).toContain('src="/characters/ideator-yagyong.svg"');
    expect(html).toContain('width="128"');
    expect(html).toContain('height="128"');
    expect(html).toContain('data-group="body"');
    expect(html).toMatch(/width:128px;height:128px/);
    expect(html).toContain('aria-label="정약용"');
    expect(html).toContain("--blink:5.9s");
  });

  it("이순신 실제 rig: 반려 파츠(두루마리·도장·인영) role 과 칼 그룹", () => {
    const html = renderToString(<RiggedCharacter name="reviewer-sunsin" state={st("reject")} />);
    expect(html).toContain('aria-label="이순신"');
    expect(html).toContain("--blink:3.7s");
    expect(html).toMatch(/src="\/characters\/reviewer-sunsin\/parts\/reject_scroll\.webp"[^>]*data-role="scroll"|data-role="scroll"[^>]*reject_scroll\.webp/);
    expect(html).toMatch(/data-role="seal"/);
    expect(html).toMatch(/data-role="seal-mark"/);
    // 칼은 그룹 body(어떤 그룹 애니메이션에도 속하지 않음)
    const swords = [...html.matchAll(/<img[^>]*sword_(?:back|front)\.webp[^>]*>/g)].map(m => m[0]);
    expect(swords).toHaveLength(2);
    for (const tag of swords) expect(tag).toContain('data-group="body"');
  });

  it("정약용 실제 rig: 서책·붓은 그룹 prop, 얼굴 role 은 그룹 head, 흉배는 body", () => {
    const rig = RIGS["ideator-yagyong"];
    expect(rig).toBeDefined();
    const html = renderToString(<RiggedCharacter name="ideator-yagyong" state={idle} />);
    expect(html).toContain('aria-label="정약용"');
    expect(html).toContain("--blink:5.9s");
    const imgs = [...html.matchAll(/<img[^>]*>/g)].map(m => m[0]);
    expect(imgs).toHaveLength(rig!.parts.length + (rig!.bow ? 1 : 0));
    expect(html).not.toContain("/characters/ideator-yagyong.svg");
    for (const id of ["book", "brush"]) {
      const tag = imgs.find(t => t.includes(`/characters/ideator-yagyong/parts/${id}.webp`));
      expect(tag, id).toBeDefined();
      expect(tag!, id).toContain('data-group="prop"');
    }
    const badge = imgs.find(t => t.includes("/parts/badge.webp"));
    expect(badge).toContain('data-group="body"');
    const faceRoles = ["eyes-open", "eyes-closed", "eyes-happy", "mouth", "mouth-open"];
    for (const role of faceRoles) {
      const tag = imgs.find(t => t.includes(`data-role="${role}"`));
      expect(tag, role).toBeDefined();
      expect(tag!, role).toContain('data-group="head"');
    }
    expect(rig!.facing).toBe("right");
  });

  it("done 이면 data-face=happy, summoned 이면 talk, 그 외 rest", () => {
    const r = (b: ManagerState["body"]) => renderToString(<RiggedCharacter name="planner-dojeon" state={st(b)} rig={fixture} />);
    expect(r("done")).toContain('data-face="happy"');
    expect(r("summoned")).toContain('data-face="talk"');
    for (const b of ["idle", "working", "report", "reject"] as const) expect(r(b)).toContain('data-face="rest"');
  });

  it("animate=false 면 data-animate=\"false\", 기본은 true", () => {
    expect(renderToString(<RiggedCharacter name="planner-dojeon" state={st("done", false)} rig={fixture} />))
      .toContain('data-animate="false"');
    expect(renderToString(<RiggedCharacter name="planner-dojeon" state={st("done")} rig={fixture} />))
      .toContain('data-animate="true"');
  });

  it("bow 가 null 이면 시트 img 를 출력하지 않는다", () => {
    const rig: RigData = { ...fixture, bow: null };
    const html = renderToString(<RiggedCharacter name="planner-dojeon" state={st("report")} rig={rig} />);
    expect(html.match(/<img/g)).toHaveLength(fixture.parts.length);
    expect(html).not.toContain("bow.webp");
    expect(html).toContain('data-bow="false"');
  });
});

describe("RiggedCharacter — CSS", () => {
  it("머리 그룹 eyes-closed 규칙에 breathe 와 blink 가 한 animation 목록에 함께 있다", () => {
    const r = rules.find(x => x.sel.includes('data-role="eyes-closed"') && /animation\s*:/.test(x.body));
    expect(r).toBeDefined();
    const decls = animationDecls(r!.body);
    expect(decls).toHaveLength(1);
    expect(decls[0]).toMatch(/\bbreathe\b/);
    expect(decls[0]).toMatch(/\bblink-closed\b[^,]*step-end/);
  });

  it("규칙마다 animation 선언은 최대 1개", () => {
    for (const r of rules) expect(animationDecls(r.body).length, r.sel).toBeLessThanOrEqual(1);
  });

  it("숨쉬기 1.25px, idle 3.5s · working 2.8s, working 소품은 breathe-rock(±2°)", () => {
    expect(css).toMatch(/@keyframes breathe\s*\{[^}]*translateY\(0\)[\s\S]*?translateY\(-1\.25px\)/);
    expect(css).toMatch(/--breathe:\s*3\.5s/);
    expect(css).toMatch(/--breathe:\s*2\.8s/);
    const rock = css.match(/@keyframes breathe-rock\s*\{([\s\S]*?)\n\}/)![1];
    expect(rock).toMatch(/rotate\(2deg\)/);
    expect(rock).toMatch(/rotate\(-2deg\)/);
  });

  it("깜빡임: 감긴 눈은 마지막 2.5% 구간만 보인다", () => {
    const closed = css.match(/@keyframes blink-closed\s*\{([\s\S]*?)\n\}/)![1];
    expect(closed).toMatch(/0%\s*\{\s*opacity:\s*0/);
    expect(closed).toMatch(/97\.5%\s*\{\s*opacity:\s*1/);
    const open = css.match(/@keyframes blink-open\s*\{([\s\S]*?)\n\}/)![1];
    expect(open).toMatch(/97\.5%\s*\{\s*opacity:\s*0/);
  });

  it("국궁 타임라인: 2.4s, 20.8%/45.8%/62.5%/79.2%, steps(11)", () => {
    const strip = css.match(/@keyframes bow-strip\s*\{([\s\S]*?)\n\}/)![1];
    for (const p of ["20.8%", "45.8%", "62.5%", "79.2%"]) expect(strip).toContain(p);
    expect(strip.match(/steps\(11\)/g)).toHaveLength(2);
    expect(strip).toMatch(/translateX\(calc\(var\(--fw\) \* -11\)\)/);
    expect(css).toMatch(/bow-strip 2\.4s/);
    expect(css).toMatch(/bow-sheet 2\.4s/);
    expect(css).toMatch(/bow-parts 2\.4s/);
  });

  it("1회성 타임라인은 data-animate=false 에서 꺼지고, 모두 backwards 채움", () => {
    for (const k of ["summon-head", "summon-body", "mouth-talk", "nod", "fade-in", "seal-stamp", "hold-hidden", "bow-strip", "bow-sheet", "bow-parts"]) {
      const users = rules.filter(r => new RegExp(`animation\\s*:[^;]*\\b${k}\\b`).test(r.body));
      expect(users.length, k).toBeGreaterThan(0);
      for (const u of users) {
        expect(u.sel, k).toContain(':not([data-animate="false"])');
        expect(u.body, k).toMatch(new RegExp(`\\b${k}\\b[^,;]*backwards`));
      }
    }
  });

  it("reduced-motion 이면 모든 애니메이션을 끈다", () => {
    expect(css).toMatch(/@media \(prefers-reduced-motion: reduce\)\s*\{[\s\S]*animation:\s*none\s*!important/);
  });

  it("품위 상한: 회전 ≤4°(소품 ≤2°), scale ≤1.05, transform/opacity 만, 스프링 없음", () => {
    for (const m of css.matchAll(/(-?[\d.]+)deg/g)) expect(Math.abs(Number(m[1]))).toBeLessThanOrEqual(4);
    for (const m of css.matchAll(/scale\(([\d.]+)\)/g)) {
      expect(Number(m[1])).toBeLessThanOrEqual(1.05);
      expect(Number(m[1])).toBeGreaterThanOrEqual(0.98);
    }
    for (const kf of css.matchAll(/@keyframes [\w-]+\s*\{([\s\S]*?)\n\}/g)) {
      const props = [...kf[1].matchAll(/([\w-]+)\s*:/g)].map(x => x[1]);
      for (const p of props) expect(["transform", "opacity", "animation-timing-function"]).toContain(p);
    }
    expect(css).not.toMatch(/cubic-bezier/);
  });
});
