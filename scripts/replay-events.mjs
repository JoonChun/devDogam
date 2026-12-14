#!/usr/bin/env node
// replay-events.mjs — 시나리오를 events/stream.jsonl 에 시간차로 재생한다.
// 사용: node scripts/replay-events.mjs --scenario <name> [--speed N] [--out PATH] [--list]
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const scenarios = JSON.parse(fs.readFileSync(path.join(here, "replay-scenarios.json"), "utf8"));

const args = process.argv.slice(2);
const opt = (k) => {
  const i = args.indexOf(k);
  return i >= 0 ? args[i + 1] : undefined;
};

if (args.includes("--list")) {
  for (const s of scenarios) console.log(`${s.name}\t${s.description}`);
  process.exit(0);
}

const name = opt("--scenario");
const scenario = scenarios.find((s) => s.name === name);
if (!scenario) {
  console.error(`알 수 없는 시나리오: ${name ?? "(없음)"}. 가능: ${scenarios.map((s) => s.name).join(", ")}`);
  process.exit(1);
}
const speed = Number(opt("--speed") ?? 1);
if (!(speed > 0)) {
  console.error("--speed 는 0 보다 큰 수여야 한다");
  process.exit(1);
}
const out = path.resolve(opt("--out") ?? path.join(here, "..", "events", "stream.jsonl"));
fs.mkdirSync(path.dirname(out), { recursive: true });

// Array.prototype.sort 는 안정 정렬이다.
const steps = [...scenario.steps].sort((a, b) => a.at - b.at);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

let prev = 0;
for (const step of steps) {
  await sleep((step.at - prev) / speed);
  prev = step.at;
  if (step.type === "connection") {
    console.error("브라우저 개발자도구 Network 에서 Offline→Online 전환");
    continue;
  }
  const line = {
    id: crypto.randomUUID(),
    timestamp: Date.now(),
    type: step.type,
    agentName: step.agentName,
    taskId: `replay-${scenario.name}`,
  };
  if (step.agentId) line.agentId = step.agentId;
  fs.appendFileSync(out, JSON.stringify(line) + "\n");
}
