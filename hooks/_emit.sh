#!/usr/bin/env bash
# _emit.sh — on-subagent-*.sh 가 source 하는 공용 함수 (직접 실행하지 않음)
# 출력 디렉터리: ${DEVDOGAM_EVENTS_DIR:-<이 스크립트 폴더>/../events}

_EMIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# stdin JSON 에서 키 하나를 grep 으로 뽑는다 (jq 없을 때 폴백)
_grep_field() {
  printf '%s' "$1" | grep -oE "\"$2\"[[:space:]]*:[[:space:]]*\"[^\"]+\"" | head -1 | cut -d'"' -f4
}

emit_event() {
  local type="$1"
  local events_dir="${DEVDOGAM_EVENTS_DIR:-$_EMIT_DIR/../events}"
  local stdin_json agent_name="" agent_id=""
  stdin_json=$(cat)

  if command -v jq >/dev/null 2>&1; then
    agent_name=$(printf '%s' "$stdin_json" | jq -r '(.agent_type // .agent_name // .agentName // .tool_name // "unknown") | tostring' 2>/dev/null)
    agent_id=$(printf '%s' "$stdin_json" | jq -r '(.agent_id // empty) | tostring' 2>/dev/null)
  fi
  if [ -z "$agent_name" ]; then
    local k
    for k in agent_type agent_name agentName tool_name; do
      agent_name=$(_grep_field "$stdin_json" "$k")
      [ -n "$agent_name" ] && break
    done
    [ -z "$agent_name" ] && agent_name="unknown"
    [ -z "$agent_id" ] && agent_id=$(_grep_field "$stdin_json" agent_id)
  fi

  local event_id ts task_id_file short_uuid task_id
  event_id=$(cat /proc/sys/kernel/random/uuid 2>/dev/null || echo "uuid-fallback-$(date +%s%N)")
  ts=$(date +%s%3N 2>/dev/null)
  if [ -z "$ts" ] || [ "${#ts}" -ne 13 ]; then
    ts="$(date +%s)000"
  fi

  task_id_file="${TMPDIR:-/tmp}/dogam_task_id"
  if [ ! -f "$task_id_file" ]; then
    short_uuid=$(tr -d '-' </proc/sys/kernel/random/uuid 2>/dev/null | head -c 8)
    [ -z "$short_uuid" ] && short_uuid=$(date +%s)
    echo "task-$short_uuid" > "$task_id_file" 2>/dev/null || true
  fi
  task_id=$(cat "$task_id_file" 2>/dev/null || echo "task-fallback")

  local line=""
  if command -v jq >/dev/null 2>&1; then
    line=$(jq -c -n \
      --arg id "$event_id" --argjson ts "$ts" --arg type "$type" \
      --arg agent "$agent_name" --arg task "$task_id" --arg aid "$agent_id" \
      '{id:$id,timestamp:$ts,type:$type,agentName:$agent,taskId:$task} + (if $aid != "" then {agentId:$aid} else {} end)' 2>/dev/null)
  fi
  if [ -z "$line" ]; then
    local esc
    esc() { printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g; s/[[:cntrl:]]/ /g'; }
    line="{\"id\":\"$(esc "$event_id")\",\"timestamp\":$ts,\"type\":\"$type\",\"agentName\":\"$(esc "$agent_name")\",\"taskId\":\"$(esc "$task_id")\""
    [ -n "$agent_id" ] && line="$line,\"agentId\":\"$(esc "$agent_id")\""
    line="$line}"
  fi

  local rc
  mkdir -p "$events_dir" 2>/dev/null
  printf '%s\n' "$line" >> "$events_dir/stream.jsonl" 2>/dev/null
  rc=$?
  if [ "$rc" -ne 0 ]; then
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] append failed ($rc) type=$type agent=$agent_name" >> "$events_dir/hook-errors.log" 2>/dev/null || true
  fi
  return 0
}
