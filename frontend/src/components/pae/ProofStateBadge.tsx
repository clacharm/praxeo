import type { ProofStateEnum } from "../../lib/api/generated/model";
import { PROOF_STATE_LABELS, PROOF_STATE_STYLES } from "../../lib/pae";

/** État d'une preuve dans le circuit : brouillon, soumise, validée, à retravailler. */
export function ProofStateBadge({ state }: { state: ProofStateEnum }) {
  return <span className={`rounded px-1.5 py-0.5 text-xs font-medium ${PROOF_STATE_STYLES[state]}`}>{PROOF_STATE_LABELS[state]}</span>;
}
