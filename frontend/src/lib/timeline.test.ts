import { describe, expect, it } from "vitest";

import type { PortfolioOutcome } from "./api/generated/model";
import { milestones, monthKey, monthLabel, monthRange, timeline } from "./timeline";

const outcome = (code: string, extra: Partial<PortfolioOutcome> = {}): PortfolioOutcome => ({
  uuid: code,
  code,
  text: "",
  level: 2,
  proof_count: 0,
  validated_proof_count: 0,
  strength: "none",
  traces: [],
  current: null,
  validations: [],
  positioning: null,
  axes: [],
  ...extra,
});

const trace = (title: string, captured_at: string, in_proof = false) => ({
  uuid: title,
  title,
  captured_at,
  situation: "SAÉ 3.01",
  situation_uuid: "x1",
  context_status: "done" as const,
  in_proof,
});

const evaluation = (date: string, level: "acquired" | "in_progress") => ({ level, date, situation: "SAÉ 3.01", regression: false, regression_decision: "" as const });

describe("frise du PAÉ", () => {
  it("test_mois", () => {
    expect(monthKey("2026-09-30T23:30:00Z")).toBe("2026-10"); // minuit passé à Paris
    expect(monthRange("2026-11", "2027-02")).toEqual(["2026-11", "2026-12", "2027-01", "2027-02"]);
    expect(monthLabel("2027-01")).toMatch(/janv/);
  });

  it("test_jalons_d_un_ac", () => {
    const o = outcome("AC21.01", {
      traces: [trace("Courbe", "2026-12-03T09:00:00Z", true), trace("Schéma", "2026-09-30T14:00:00Z")],
      validations: [evaluation("2026-11-27T10:00:00Z", "acquired")],
      current: evaluation("2026-11-27T10:00:00Z", "acquired"),
      positioning: { value: "acquired", date: "2026-10-15T10:00:00Z", situation: null },
    });
    expect(milestones(o).map((m) => m.kind)).toEqual(["trace", "positioning", "evaluation", "trace"]);
    expect(milestones(o)[3]).toMatchObject({ href: "/traces/Courbe", done: true });
  });

  it("test_frise", () => {
    const t = timeline([
      outcome("AC21.01", { traces: [trace("Schéma", "2026-09-30T14:00:00Z")] }),
      outcome("AC21.02", { current: evaluation("2026-12-04T10:00:00Z", "in_progress") }),
      outcome("AC21.03"),
    ]);
    expect(t.months).toEqual(["2026-09", "2026-10", "2026-11", "2026-12"]);
    expect(t.rows[1]?.byMonth.get("2026-12")?.[0]).toMatchObject({ kind: "evaluation", level: "in_progress" });
    expect(timeline([outcome("AC21.03")]).months).toEqual([]);
  });
});
