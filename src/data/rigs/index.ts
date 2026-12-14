// 자동 생성: art/blender/scripts/postprocess.py — 직접 고치지 말 것
// 항목 형식: import j from "./<name>.json" 뒤 RIGS 에 `"<name>": j as RigData`

import rig_ideator_yagyong from "./ideator-yagyong.json";
import rig_implementer_yeongsil from "./implementer-yeongsil.json";
import rig_planner_dojeon from "./planner-dojeon.json";
import rig_reviewer_sunsin from "./reviewer-sunsin.json";

import type { ManagerName, RigData } from "@/lib/rig/types";

export const RIGS: Partial<Record<ManagerName, RigData>> = {
  "ideator-yagyong": rig_ideator_yagyong as RigData,
  "implementer-yeongsil": rig_implementer_yeongsil as RigData,
  "planner-dojeon": rig_planner_dojeon as RigData,
  "reviewer-sunsin": rig_reviewer_sunsin as RigData,
};
