"use client";
// ── useWorldDriver — 월드 드라이버를 실제 store·document·setTimeout 에 연결 (Task 8) ──
// 모듈 import 시점에는 아무것도 실행하지 않는다(SSR 안전). 시작·정리는 useEffect 안에서만.

import { useEffect } from "react";
import { useEventStore } from "@/stores/eventStore";
import { useWorldStore } from "@/stores/worldStore";
import { startWorldDriver } from "./worldDriver";

export function useWorldDriver(): void {
  useEffect(() => {
    return startWorldDriver({
      now: () => Date.now(),
      dispatch: (i) => useWorldStore.getState().dispatch(i),
      getWorld: () => useWorldStore.getState().world,
      subscribeWorld: (cb) => useWorldStore.subscribe((s, prev) => { if (s.world !== prev.world) cb(); }),
      subscribeEvent: (cb) => useEventStore.subscribe((s, prev) => {
        if (s.lastEvent !== prev.lastEvent && s.lastEvent !== null) cb(s.lastEvent);
      }),
      subscribeConnectionOpen: (cb) => useEventStore.subscribe((s, prev) => {
        if (s.connectionEpoch > prev.connectionEpoch) cb();
      }),
      isHidden: () => document.visibilityState === "hidden",
      subscribeVisibility: (cb) => {
        document.addEventListener("visibilitychange", cb);
        return () => document.removeEventListener("visibilitychange", cb);
      },
      setTimer: (fn, ms) => setTimeout(fn, ms),
      clearTimer: (h) => clearTimeout(h as ReturnType<typeof setTimeout>),
      resetActive: () => useEventStore.getState().resetActive(),
    });
  }, []);
}
