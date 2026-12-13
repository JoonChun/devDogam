// ── worldStore.ts — 매니저 월드 상태 (Task 8) ────────────────────────────────
// 순수 리듀서 reduce(world, input) 를 감싼 zustand 저장소. 입력은 useWorldDriver 가 넣는다.

import { create } from "zustand";
import { createWorld, reduce } from "@/lib/rig/world";
import type { World, WorldInput } from "@/lib/rig/types";

interface WorldStoreState {
  world: World;
  dispatch(i: WorldInput): void;
}

export const useWorldStore = create<WorldStoreState>()((set) => ({
  world: createWorld(0),
  dispatch(i: WorldInput) {
    set((s) => {
      const next = reduce(s.world, i);
      return next === s.world ? s : { world: next };
    });
  },
}));
