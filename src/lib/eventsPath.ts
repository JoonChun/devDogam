// ── 이벤트 스트림 파일 경로 — hooks/_emit.sh 와 같은 규칙 ─────────────────────────
// 훅: ${DEVDOGAM_EVENTS_DIR:-<hooks>/../events}/stream.jsonl. SSE route 도 같은 변수를 따른다
// (기본값은 dev 서버 cwd = devDogam/ 기준 events/ 로 그대로).

import { resolve } from "path";

export function eventsStreamPath(
  env: Record<string, string | undefined> = process.env,
  cwd: string = process.cwd(),
): string {
  const dir = env.DEVDOGAM_EVENTS_DIR;
  return resolve(cwd, dir ? dir : "events", "stream.jsonl");
}
