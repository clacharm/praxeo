import type { AssessmentLevelEnum, PortfolioOutcome } from "./api/generated/model";

/** Un jalon de la frise d'un AC : une trace déposée, une évaluation publiée, un positionnement. */
export type Milestone =
  | { kind: "trace"; date: string; label: string; href: string; done: boolean }
  | { kind: "evaluation"; date: string; label: string; level: AssessmentLevelEnum }
  | { kind: "positioning"; date: string; label: string };

/** Clé de mois « AAAA-MM », à l'heure de Paris. */
export function monthKey(iso: string): string {
  const parts = new Intl.DateTimeFormat("fr-FR", { timeZone: "Europe/Paris", year: "numeric", month: "2-digit" }).formatToParts(new Date(iso));
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  return `${get("year")}-${get("month")}`;
}

/** Tous les mois de « from » à « to » compris (clés « AAAA-MM »). */
export function monthRange(from: string, to: string): string[] {
  const out: string[] = [];
  let [y, m] = from.split("-").map(Number) as [number, number];
  const [ty, tm] = to.split("-").map(Number) as [number, number];
  while (y < ty || (y === ty && m <= tm)) {
    out.push(`${y}-${String(m).padStart(2, "0")}`);
    m += 1;
    if (m > 12) [y, m] = [y + 1, 1];
  }
  return out;
}

export function monthLabel(key: string): string {
  const [y, m] = key.split("-").map(Number) as [number, number];
  return new Date(Date.UTC(y, m - 1, 15)).toLocaleDateString("fr-FR", { month: "short", year: "2-digit", timeZone: "UTC" });
}

/** Jalons d'un AC, dans l'ordre chronologique. Une évaluation courante déjà parmi les validations n'est comptée qu'une fois. */
export function milestones(o: PortfolioOutcome): Milestone[] {
  const out: Milestone[] = o.traces.map((t) => ({
    kind: "trace",
    date: t.captured_at,
    label: `Trace « ${t.title} » (${t.situation})`,
    href: `/traces/${t.uuid}`,
    done: t.in_proof,
  }));
  const evaluations = [...o.validations, ...(o.current ? [o.current] : [])];
  const seen = new Set<string>();
  for (const e of evaluations) {
    const key = `${e.date}|${e.level}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push({ kind: "evaluation", date: e.date, label: `Évaluation (${e.situation ?? "hors situation"})`, level: e.level });
  }
  if (o.positioning) out.push({ kind: "positioning", date: o.positioning.date, label: "Positionnement de l'étudiant" });
  return out.sort((a, b) => a.date.localeCompare(b.date));
}

/** Frise : les mois couverts et, pour chaque AC, ses jalons rangés par mois. */
export function timeline(outcomes: readonly PortfolioOutcome[]): { months: string[]; rows: { outcome: PortfolioOutcome; byMonth: Map<string, Milestone[]> }[] } {
  const rows = outcomes.map((outcome) => {
    const byMonth = new Map<string, Milestone[]>();
    for (const m of milestones(outcome)) {
      const key = monthKey(m.date);
      byMonth.set(key, [...(byMonth.get(key) ?? []), m]);
    }
    return { outcome, byMonth };
  });
  const keys = rows.flatMap((r) => [...r.byMonth.keys()]).sort();
  const first = keys[0];
  const last = keys[keys.length - 1];
  return { months: first && last ? monthRange(first, last) : [], rows };
}
