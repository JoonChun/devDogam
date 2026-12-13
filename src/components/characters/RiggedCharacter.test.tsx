// ── RiggedCharacter 단위 시험 (Task 9) ───────────────────────────────────────
// SSR 이미지 스택 + CSS 루프 (스펙 §5.4·§5.6). node 환경에서 renderToString 으로 확인한다.

import { describe, it, expect, vi } from "vitest";
import { existsSync, readFileSync } from "fs";
import { resolve } from "path";
import { renderToString } from "react-dom/server";
import type { ManagerName, ManagerState, RigData } from "@/lib/rig/types";
import { BOW_DOWN_MS, BOW_FRAMES, BOW_HOLD_MS, BOW_UP_MS, CARPET_IN_MS, DISPLAY_BOX, REPORT_MS } from "@/lib/rig/constants";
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

// ── 국궁 타임라인 풀이: CSS 키프레임을 직접 읽어 시각 t(ms)에 보이는 포즈를 계산한다 ──────────────
// 포즈 0 = 파츠, 포즈 k(1..12) = 시트 프레임 k-1. CSS 규칙: 키프레임의 animation-timing-function 은 그 키프레임에서
// 시작하는 구간에 걸린다. steps(n[, jump-end]) = floor(u·n)/n, steps(n, jump-start) = (floor(u·n)+1)/n.
type Kf = { at: number; value: number; timing: string | null };
const keyframes = (name: string, value: (body: string) => number): Kf[] => {
  const body = css.match(new RegExp(`@keyframes ${name}\\s*\\{([\\s\\S]*?)\\n\\}`))![1];
  const out: Kf[] = [];
  for (const m of body.matchAll(/([\d.]+)%(?:\s*,\s*([\d.]+)%)?\s*\{([^}]*)\}/g)) {
    const timing = m[3].match(/animation-timing-function:\s*([^;]+);/)?.[1].trim() ?? null;
    for (const at of [m[1], m[2]].filter(Boolean)) out.push({ at: Number(at), value: value(m[3]), timing });
  }
  return out.sort((a, b) => a.at - b.at);
};
const ease = (timing: string, u: number): number => {
  if (timing === "linear") return u;
  if (timing === "step-end") return u >= 1 ? 1 : 0;
  if (timing === "step-start") return 1;
  const m = timing.match(/^steps\((\d+)(?:,\s*(jump-end|end|jump-start|start))?\)$/);
  if (!m) throw new Error(`unsupported timing ${timing}`);
  const n = Number(m[1]);
  const start = m[2] === "jump-start" || m[2] === "start";
  return Math.min(1, (Math.floor(u * n) + (start ? 1 : 0)) / n);
};
const sample = (kfs: Kf[], animTiming: string, tMs: number): number => {
  const off = (tMs / REPORT_MS) * 100;
  for (let i = 0; i < kfs.length - 1; i++) {
    const a = kfs[i], b = kfs[i + 1];
    if (off >= a.at && off < b.at) return a.value + (b.value - a.value) * ease(a.timing ?? animTiming, (off - a.at) / (b.at - a.at));
  }
  return kfs[kfs.length - 1].value;
};
const opacityOf = (b: string) => Number(b.match(/opacity:\s*([\d.]+)/)![1]);
const stripFrameOf = (b: string) => {
  const t = b.match(/transform:\s*translateX\(([^;]*)\);/)![1];
  if (t === "0") return 0;
  return -Number(t.match(/^calc\(var\(--fw\) \* (-?\d+)\)$/)![1]);
};
/** 2.4s 동안 1ms 마다 { t, pose } (부분 투명 겹침이 없는지도 확인) */
const bowPoseTimeline = () => {
  const parts = keyframes("bow-parts", opacityOf);
  const sheet = keyframes("bow-sheet", opacityOf);
  const strip = keyframes("bow-strip", stripFrameOf);
  const out: { t: number; pose: number }[] = [];
  for (let t = 0; t < REPORT_MS; t++) {
    const po = sample(parts, "step-end", t), so = sample(sheet, "step-end", t);
    if (po + so !== 1 || (po !== 0 && po !== 1)) throw new Error(`t=${t}: parts ${po} + sheet ${so} != 1`);
    out.push({ t, pose: po === 1 ? 0 : Math.round(sample(strip, "linear", t)) + 1 });
  }
  return out;
};
/** 연속 구간 [{pose, from, to(배타)}] */
const runsOf = (tl: { t: number; pose: number }[]) => {
  const runs: { pose: number; from: number; to: number }[] = [];
  for (const { t, pose } of tl) {
    const last = runs[runs.length - 1];
    if (last && last.pose === pose) last.to = t + 1;
    else runs.push({ pose, from: t, to: t + 1 });
  }
  return runs;
};

/** WebP(VP8X/VP8L/VP8) 캔버스 크기 */
const webpSize = (buf: Buffer): { w: number; h: number } => {
  expect(buf.toString("ascii", 0, 4)).toBe("RIFF");
  expect(buf.toString("ascii", 8, 12)).toBe("WEBP");
  const kind = buf.toString("ascii", 12, 16);
  if (kind === "VP8X") return { w: 1 + buf.readUIntLE(24, 3), h: 1 + buf.readUIntLE(27, 3) };
  if (kind === "VP8L") {
    const b = buf.readUInt32LE(21);
    return { w: 1 + (b & 0x3fff), h: 1 + ((b >> 14) & 0x3fff) };
  }
  return { w: buf.readUInt16LE(26) & 0x3fff, h: buf.readUInt16LE(28) & 0x3fff };
};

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

  it("bow.frames 가 BOW_FRAMES 가 아니면 시트를 쓰지 않고 파츠 그대로(data-bow=false)", () => {
    expect(fixture.bow!.frames).toBe(BOW_FRAMES);
    const rig: RigData = { ...fixture, bow: { ...fixture.bow!, frames: 10 } };
    const html = renderToString(<RiggedCharacter name="planner-dojeon" state={st("report")} rig={rig} />);
    expect(html.match(/<img/g)).toHaveLength(fixture.parts.length);
    expect(html).toContain('data-bow="false"');
  });

  it("실제 매니저 4인 rig: bow 12프레임, 프레임 = 캔버스 크기, 시트 파일 크기 = frames×frameW × frameH, 스트립 높이 = 박스", () => {
    const names: ManagerName[] = ["planner-dojeon", "implementer-yeongsil", "reviewer-sunsin", "ideator-yagyong"];
    for (const n of names) {
      const rig = RIGS[n];
      expect(rig, n).toBeDefined();
      const bow = rig!.bow!;
      expect(bow, n).not.toBeNull();
      expect(bow.frames, n).toBe(BOW_FRAMES);
      expect([bow.frameW, bow.frameH], n).toEqual([rig!.canvas.w, rig!.canvas.h]);
      expect(bow.src, n).toBe(`/characters/${n}/bow.webp`);
      const file = resolve(__dirname, "../../../public", bow.src.slice(1));
      expect(existsSync(file), file).toBe(true);
      expect(webpSize(readFileSync(file)), n).toEqual({ w: bow.frames * bow.frameW, h: bow.frameH });
      expect(rig!.display, n).toEqual(DISPLAY_BOX);
      const html = renderToString(<RiggedCharacter name={n} state={st("report")} />);
      expect(html, n).toContain('data-bow="true"');
      const strip = html.match(/<img[^>]*bow\.webp[^>]*>/)![0];
      expect(strip, n).toContain(`width="${BOW_FRAMES * DISPLAY_BOX.w}"`);
      expect(strip, n).toContain(`height="${DISPLAY_BOX.h}"`);
      expect(strip, n).toContain(`width:${BOW_FRAMES * DISPLAY_BOX.w}px;height:${DISPLAY_BOX.h}px`);
    }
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

  it("국궁 타임라인: 2.4s, 구간 경계 % 는 constants 에서, steps(BOW_FRAMES-1)·-(BOW_FRAMES-1)", () => {
    const strip = css.match(/@keyframes bow-strip\s*\{([\s\S]*?)\n\}/)![1];
    const pctOf = (ms: number) => `${+((ms / REPORT_MS) * 100).toFixed(4)}%`;
    const bounds = [CARPET_IN_MS, CARPET_IN_MS + BOW_DOWN_MS, CARPET_IN_MS + BOW_DOWN_MS + BOW_HOLD_MS,
      CARPET_IN_MS + BOW_DOWN_MS + BOW_HOLD_MS + BOW_UP_MS].map(pctOf);
    expect(bounds).toEqual(["20.8333%", "45.8333%", "62.5%", "79.1667%"]);
    for (const p of bounds) expect(strip).toContain(p);
    const last = BOW_FRAMES - 1;
    expect(strip).toContain(`steps(${last}, jump-end)`);
    expect(strip).toContain(`steps(${last}, jump-start)`);
    expect(strip.match(/steps\(\d+/g)).toEqual([`steps(${last}`, `steps(${last}`]);
    expect(strip.match(/translateX\(calc\(var\(--fw\) \* (-\d+)\)\)/g)).toEqual(
      Array(2).fill(`translateX(calc(var(--fw) * -${last}))`));
    expect(REPORT_MS).toBe(2400);
    expect(css).toMatch(/bow-strip 2\.4s linear/);
    expect(css).toMatch(/bow-sheet 2\.4s step-end/);
    expect(css).toMatch(/bow-parts 2\.4s step-end/);
  });

  it("국궁 프레임 표: 내려가기·올라오기 모두 12프레임을 빠짐없이, 멈춤 ≥0.3s, 파츠↔시트는 겹침 없이 한 번에", () => {
    const runs = runsOf(bowPoseTimeline());
    if (process.env.PRINT_BOW_TABLE) console.log(runs.map(r => `pose ${String(r.pose).padStart(2)}  ${r.from}–${r.to}ms  (${r.to - r.from}ms)`).join("\n"));
    const descent = Array.from({ length: BOW_FRAMES + 1 }, (_, k) => k); // 0..12
    const rise = Array.from({ length: BOW_FRAMES }, (_, k) => BOW_FRAMES - 1 - k); // 11..0
    expect(runs.map(r => r.pose)).toEqual([...descent, ...rise]);
    const down0 = CARPET_IN_MS, hold0 = down0 + BOW_DOWN_MS, up0 = hold0 + BOW_HOLD_MS, up1 = up0 + BOW_UP_MS;
    const near = (a: number, b: number) => expect(Math.abs(a - b), `${a} vs ${b}`).toBeLessThanOrEqual(1);
    near(runs[0].to, down0); // 파츠 → 시트 프레임 0(포즈 1)
    near(runs[BOW_FRAMES].from, hold0); // 포즈 12 도달 = 내려가기 0.6s
    near(runs[BOW_FRAMES].to, up0); // 멈춤 0.4s 뒤 올라오기 시작
    expect(runs[BOW_FRAMES].to - runs[BOW_FRAMES].from).toBeGreaterThanOrEqual(300);
    expect(runs[BOW_FRAMES].from - runs[0].to).toBeGreaterThanOrEqual(BOW_DOWN_MS - 1);
    near(runs[runs.length - 1].from, up1); // 포즈 1 다음 파츠 복귀
    // 내려가기 1..11 은 600/11ms, 올라오기 11..1 은 400/11ms 씩 고르게
    for (const r of runs.slice(1, BOW_FRAMES)) expect(Math.abs(r.to - r.from - BOW_DOWN_MS / 11)).toBeLessThanOrEqual(1);
    for (const r of runs.slice(BOW_FRAMES + 1, -1)) expect(Math.abs(r.to - r.from - BOW_UP_MS / 11)).toBeLessThanOrEqual(1);
  });

  it("시트·스트립·파츠는 같은 박스: .sheet inset 0·overflow hidden, .strip 왼쪽 위 0, .part 100%", () => {
    const body = (sel: string) => rules.find(r => r.sel === sel)!.body;
    expect(body(".sheet")).toMatch(/position:\s*absolute/);
    expect(body(".sheet")).toMatch(/inset:\s*0/);
    expect(body(".sheet")).toMatch(/overflow:\s*hidden/);
    expect(body(".strip")).toMatch(/top:\s*0/);
    expect(body(".strip")).toMatch(/left:\s*0/);
    expect(body(".strip")).toMatch(/max-width:\s*none/);
    expect(body(".part")).toMatch(/inset:\s*0/);
    expect(body(".part")).toMatch(/width:\s*100%/);
    expect(body(".part")).toMatch(/height:\s*100%/);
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
