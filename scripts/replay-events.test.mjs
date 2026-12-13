import { describe, it, expect, afterEach } from "vitest";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const script = path.join(here, "replay-events.mjs");
const scenarios = JSON.parse(fs.readFileSync(path.join(here, "replay-scenarios.json"), "utf8"));
const tmpDirs = [];

function run(args) {
  return spawnSync(process.execPath, [script, ...args], { encoding: "utf8" });
}
function tmpOut() {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), "replay-"));
  tmpDirs.push(d);
  return path.join(d, "sub", "stream.jsonl");
}
afterEach(() => {
  while (tmpDirs.length) fs.rmSync(tmpDirs.pop(), { recursive: true, force: true });
});

describe("replay-scenarios.json", () => {
  it("6종이며 모두 description 이 있다", () => {
    expect(scenarios.map((s) => s.name)).toEqual([
      "explore-parallel", "nested-delegation", "long-task",
      "disconnect", "all-four-end", "same-manager-consecutive",
    ]);
    for (const s of scenarios) expect(s.description.length).toBeGreaterThan(0);
  });
});

describe("replay-events.mjs", () => {
  it("nested-delegation 을 6줄로 기록한다", () => {
    const out = tmpOut();
    const r = run(["--scenario", "nested-delegation", "--speed", "1000", "--out", out]);
    expect(r.status).toBe(0);
    const lines = fs.readFileSync(out, "utf8").trim().split("\n").map((l) => JSON.parse(l));
    expect(lines).toHaveLength(6);
    expect(lines.map((l) => l.type.replace("agent_", ""))).toEqual(["start", "start", "start", "end", "end", "end"]);
    const steps = scenarios.find((s) => s.name === "nested-delegation").steps;
    lines.forEach((l, i) => {
      expect(l.taskId).toBe("replay-nested-delegation");
      expect(l.agentId).toBe(steps[i].agentId);
      expect(l.agentName).toBe(steps[i].agentName);
      expect(String(l.timestamp)).toHaveLength(13);
      expect(typeof l.id).toBe("string");
    });
    expect(new Set(lines.map((l) => l.id)).size).toBe(6);
  });

  it("connection 단계는 줄을 쓰지 않고 stderr 로 안내한다", () => {
    const out = tmpOut();
    const r = run(["--scenario", "disconnect", "--speed", "1000", "--out", out]);
    expect(r.status).toBe(0);
    expect(fs.readFileSync(out, "utf8").trim().split("\n")).toHaveLength(2);
    expect(r.stderr).toContain("Offline");
  });

  it("--list 는 6개 이름을 출력한다", () => {
    const r = run(["--list"]);
    expect(r.status).toBe(0);
    for (const s of scenarios) expect(r.stdout).toContain(s.name);
  });

  it("없는 이름이면 종료 코드 1", () => {
    const r = run(["--scenario", "nope", "--out", tmpOut()]);
    expect(r.status).toBe(1);
  });
});
