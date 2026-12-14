import { describe, expect, it } from "vitest";
import { resolve } from "path";
import { eventsStreamPath } from "./eventsPath";

describe("eventsStreamPath — hooks/_emit.sh 와 같은 DEVDOGAM_EVENTS_DIR 규칙", () => {
  it("변수가 없으면 <cwd>/events/stream.jsonl (기존 기본값)", () => {
    expect(eventsStreamPath({}, "/repo")).toBe(resolve("/repo", "events/stream.jsonl"));
  });

  it("빈 문자열도 없는 것으로 본다(셸 ${VAR:-기본값} 과 같음)", () => {
    expect(eventsStreamPath({ DEVDOGAM_EVENTS_DIR: "" }, "/repo")).toBe(resolve("/repo", "events/stream.jsonl"));
  });

  it("절대 경로면 그 폴더의 stream.jsonl", () => {
    expect(eventsStreamPath({ DEVDOGAM_EVENTS_DIR: "/tmp/ev" }, "/repo")).toBe("/tmp/ev/stream.jsonl");
  });

  it("상대 경로는 cwd 기준", () => {
    expect(eventsStreamPath({ DEVDOGAM_EVENTS_DIR: "x/ev" }, "/repo")).toBe("/repo/x/ev/stream.jsonl");
  });
});
