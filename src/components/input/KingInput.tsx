"use client";

import { useState } from "react";
import { useEventStore } from "@/stores/eventStore";
import { useWorldStore } from "@/stores/worldStore";

/** 개발 모드에서만 보이는 모의 버튼 — 훅이 아직 보내지 않는 task_end·반려를 월드에 직접 넣는다 */
const SHOW_MOCK = process.env.NODE_ENV !== "production";

const mockButtonStyle = {
  backgroundColor: "var(--bg-hanji)",
  borderColor: "var(--bg-hanji-shadow)",
  color: "var(--color-ink)",
  fontFamily: "var(--font-serif)",
} as const;

export default function KingInput() {
  const [value, setValue] = useState("");

  const handleSend = () => {
    const text = value.trim();
    if (!text) return;
    const taskId = `mock-${Date.now()}`;
    useEventStore.getState().addEvent({
      id: `mock-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      timestamp: Date.now(),
      type: "task_start",
      agentName: "king",
      taskId,
      message: text,
    });
    setValue("");
  };

  return (
    <div
      className="h-14 flex items-center gap-3 px-4 border-t"
      style={{
        backgroundColor: "var(--bg-hanji-dark)",
        borderColor: "var(--bg-hanji-shadow)",
      }}
    >
      {/* 임금 emoji 라벨 */}
      <label
        htmlFor="king-input"
        className="text-xl shrink-0"
        aria-hidden="true"
      >
        🤴
      </label>

      {/* 입력창 */}
      <input
        id="king-input"
        type="text"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            handleSend();
          }
        }}
        placeholder="임금의 명이 이르시면…"
        aria-label="임금 입력창"
        className="flex-1 h-9 px-3 rounded-lg border text-sm"
        style={{
          backgroundColor: "var(--bg-hanji)",
          borderColor: "var(--bg-hanji-shadow)",
          color: "var(--color-ink)",
          fontFamily: "var(--font-serif)",
        }}
      />

      {SHOW_MOCK && (
        <>
          <button
            type="button"
            className="h-9 px-3 rounded-lg border text-xs shrink-0"
            style={mockButtonStyle}
            onClick={() => useWorldStore.getState().dispatch({ kind: "mock", action: "done", now: Date.now() })}
          >
            완료(모의)
          </button>
          <button
            type="button"
            className="h-9 px-3 rounded-lg border text-xs shrink-0"
            style={mockButtonStyle}
            onClick={() =>
              useWorldStore.getState().dispatch({ kind: "mock", action: "reject", name: "reviewer-sunsin", now: Date.now() })
            }
          >
            반려(모의)
          </button>
        </>
      )}
    </div>
  );
}
