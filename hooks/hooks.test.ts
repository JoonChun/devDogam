import { execFileSync, spawnSync } from "node:child_process";
import {
  copyFileSync,
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

const HOOKS = resolve(__dirname);

describe("subagent hooks", () => {
  let dir: string;
  const extra: string[] = [];

  beforeEach(() => {
    dir = mkdtempSync(join(tmpdir(), "dogam-hook-"));
  });
  afterEach(() => {
    rmSync(dir, { recursive: true, force: true });
    while (extra.length) rmSync(extra.pop()!, { recursive: true, force: true });
  });

  const env = () => ({ ...process.env, DEVDOGAM_EVENTS_DIR: dir });
  const run = (script: string, input: string) =>
    execFileSync("bash", [join(HOOKS, script)], { input, env: env() });
  const runStatus = (script: string, input: string) =>
    spawnSync("bash", [join(HOOKS, script)], { input, env: env() }).status;
  const lastLine = () => {
    const lines = readFileSync(join(dir, "stream.jsonl"), "utf8").trim().split("\n");
    return JSON.parse(lines[lines.length - 1]);
  };

  it("start: agent_type·agent_id 를 기록", () => {
    run("on-subagent-start.sh", '{"agent_type":"Explore","agent_id":"a-1"}');
    const ev = lastLine();
    expect(ev).toMatchObject({ type: "agent_start", agentName: "Explore", agentId: "a-1" });
    expect(String(ev.timestamp)).toHaveLength(13);
  });

  it("stop: agent_end 로 기록", () => {
    run("on-subagent-stop.sh", '{"agent_type":"planner-dojeon","agent_id":"p-9"}');
    expect(lastLine()).toMatchObject({
      type: "agent_end",
      agentName: "planner-dojeon",
      agentId: "p-9",
    });
  });

  it("agent_id 가 없으면 agentId 키를 넣지 않는다", () => {
    run("on-subagent-start.sh", '{"agent_type":"my-custom-agent"}');
    expect(lastLine()).not.toHaveProperty("agentId");
  });

  it("쓰기 실패 시 종료 코드 0 + hook-errors.log 기록", () => {
    mkdirSync(join(dir, "stream.jsonl")); // 파일 자리에 디렉터리 → append 실패
    const code = runStatus("on-subagent-start.sh", '{"agent_type":"Plan"}');
    expect(code).toBe(0);
    expect(readFileSync(join(dir, "hook-errors.log"), "utf8")).toMatch(/Plan/);
  });

  it("DEVDOGAM_EVENTS_DIR 미설정 시 <스크립트 폴더>/../events 에 쓴다", () => {
    const root = mkdtempSync(join(tmpdir(), "dogam-root-"));
    extra.push(root);
    mkdirSync(join(root, "hooks"));
    mkdirSync(join(root, "events"));
    for (const f of ["on-subagent-start.sh", "_emit.sh"]) {
      copyFileSync(join(HOOKS, f), join(root, "hooks", f));
    }
    const e: NodeJS.ProcessEnv = { ...process.env };
    delete e.DEVDOGAM_EVENTS_DIR;
    execFileSync("bash", [join(root, "hooks", "on-subagent-start.sh")], {
      input: '{"agent_type":"Plan","agent_id":"x"}',
      env: e,
    });
    const file = join(root, "events", "stream.jsonl");
    expect(existsSync(file)).toBe(true);
    const lines = readFileSync(file, "utf8").trim().split("\n");
    expect(lines).toHaveLength(1);
    expect(JSON.parse(lines[0])).toMatchObject({ type: "agent_start", agentName: "Plan" });
  });
});
