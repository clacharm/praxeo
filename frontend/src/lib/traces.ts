import type { TraceContext, TraceKindEnum } from "./api/generated/model";

export const TRACE_KIND_LABELS: Record<TraceKindEnum, string> = {
  photo: "Photo",
  document: "Document",
  link: "Lien",
  text: "Texte",
};

/** Les quatre questions de la contextualisation (spécification, moment « contextualiser »). */
export const CONTEXT_QUESTIONS: { key: keyof TraceContext; label: string; hint: string }[] = [
  { key: "who", label: "Qui ?", hint: "Seul ou en équipe ? Quelle était ma part du travail ?" },
  { key: "when", label: "Quand ?", hint: "À quel moment, sur quelle durée ?" },
  { key: "what", label: "Quoi ?", hint: "Quelle tâche, quel livrable, avec quelles contraintes ?" },
  { key: "where", label: "Où ?", hint: "Dans quelle situation, quel cadre (salle, entreprise, club…) ?" },
];

export const fileUrl = (sha: string) => `/api/v1/files/${sha}`;
export const thumbUrl = (sha: string, size: 320 | 1024 = 320) => `/api/v1/files/${sha}/thumb/${size}`;

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1).replace(".", ",")} Mo`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("fr-FR");
}

/** Ce qu'une trace montre : AC (uuid), CE (id) et situations professionnelles (uuid). */
export type TraceLinks = { outcomes: string[]; components: number[]; professional_situations: string[] };

export const NO_LINKS: TraceLinks = { outcomes: [], components: [], professional_situations: [] };
