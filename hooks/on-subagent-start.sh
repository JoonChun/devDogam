#!/usr/bin/env bash
# on-subagent-start.sh — Claude Code 서브에이전트 시작 훅 → agent_start 이벤트 기록
# 출력 경로·실패 로그는 _emit.sh 참고. 항상 exit 0.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/_emit.sh"
emit_event agent_start
exit 0
