import { z } from "zod";

import { INSTITUTIONAL_KINDS } from "./situations";

export const situationSchema = z
  .object({
    kind: z.enum([...INSTITUTIONAL_KINDS, "personal"]),
    semester: z.string(),
    title: z.string().trim().min(1, "Le titre est obligatoire.").max(200, "200 caractères au plus."),
    description: z.string(),
    starts_on: z.string(),
    ends_on: z.string(),
    targeted_outcomes: z.array(z.string()),
    professional_situations: z.array(z.string()),
    audience_groups: z.array(z.string()),
    audience_students: z.array(z.string()),
  })
  .refine((v) => v.kind === "personal" || v.semester !== "", {
    path: ["semester"],
    message: "Choisissez le semestre.",
  })
  .refine((v) => !v.starts_on || !v.ends_on || v.ends_on >= v.starts_on, {
    path: ["ends_on"],
    message: "La fin précède le début.",
  });

export type SituationFormValues = z.infer<typeof situationSchema>;

/** Corps envoyé à l'API : dates vides → null, pas de semestre pour une situation personnelle. */
export function toPayload(values: SituationFormValues) {
  return {
    kind: values.kind,
    semester: values.kind === "personal" ? null : values.semester,
    title: values.title.trim(),
    description: values.description,
    starts_on: values.starts_on || null,
    ends_on: values.ends_on || null,
    targeted_outcomes: values.targeted_outcomes,
    professional_situations: values.professional_situations,
    // Une situation personnelle n'a pas de public.
    audience_groups: values.kind === "personal" ? [] : values.audience_groups,
    audience_students: values.kind === "personal" ? [] : values.audience_students,
  };
}
