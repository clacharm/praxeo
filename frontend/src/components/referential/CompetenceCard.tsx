import {
  v1ReferentialCompetencesDestroy,
  v1ReferentialCompetencesPartialUpdate,
  v1ReferentialComponentsCreate,
  v1ReferentialComponentsDestroy,
  v1ReferentialComponentsPartialUpdate,
  v1ReferentialLevelsCreate,
  v1ReferentialLevelsDestroy,
  v1ReferentialLevelsPartialUpdate,
  v1ReferentialOutcomesCreate,
  v1ReferentialOutcomesDestroy,
  v1ReferentialOutcomesPartialUpdate,
  v1ReferentialProfessionalSituationsCreate,
  v1ReferentialProfessionalSituationsDestroy,
  v1ReferentialProfessionalSituationsPartialUpdate,
} from "../../lib/api/generated/endpoints/v1/v1";
import type { Competence } from "../../lib/api/generated/model";
import { AddElement, ElementControls, type Field, type Values } from "./editing";
import { SourceBadge } from "./SourceBadge";

const text = (v: Values, key: string) => String(v[key] ?? "");
const num = (v: Values, key: string) => Number(v[key]);

/** Champs d'un élément « code + texte » ; le code d'un élément national n'est pas modifiable. */
function codeText(local: boolean, textLabel = "Texte"): Field[] {
  const fields: Field[] = [{ name: "text", label: textLabel, multiline: true }];
  return local ? [{ name: "code", label: "Code" }, ...fields] : fields;
}

function codeTextPatch(local: boolean, v: Values) {
  return local ? { code: text(v, "code"), text: text(v, "text") } : { text: text(v, "text") };
}

export function CompetenceCard({ competence, canEdit = false }: { competence: Competence; canEdit?: boolean }) {
  const headingId = `competence-${competence.uuid}`;
  const local = competence.source === "local";
  const label = `la compétence ${competence.number}. ${competence.short_name}`;
  return (
    <article aria-labelledby={headingId} className="rounded-md border border-trait bg-white p-4">
      <h3 id={headingId} className="font-display text-xl font-bold text-vernis">
        {competence.number}. {competence.short_name}
        {competence.track ? (
          <span className="ml-2 rounded bg-vernis-soft px-1.5 py-0.5 align-middle font-sans text-xs font-semibold text-vernis">
            parcours {competence.track}
          </span>
        ) : (
          <span className="ml-2 rounded bg-papier px-1.5 py-0.5 align-middle font-sans text-xs font-semibold text-slate-700 ring-1 ring-trait">
            commune
          </span>
        )}
        <SourceBadge source={competence.source} />
      </h3>
      <p className="text-slate-700">{competence.name}</p>
      {canEdit && (
        <ElementControls
          name={label}
          local={local}
          fields={[
            { name: "short_name", label: "Nom court" },
            { name: "name", label: "Intitulé", multiline: true },
          ]}
          initial={{ short_name: competence.short_name, name: competence.name }}
          onSave={(v) => v1ReferentialCompetencesPartialUpdate(competence.uuid, { short_name: text(v, "short_name"), name: text(v, "name") })}
          onDelete={() => v1ReferentialCompetencesDestroy(competence.uuid)}
        />
      )}

      <h4 className="mt-3 font-semibold">Composantes essentielles</h4>
      {competence.components.length === 0 ? (
        <p className="text-sm text-slate-600">
          Non disponibles dans les sources
          <SourceBadge source="missing" />
        </p>
      ) : (
        <ul className="list-disc pl-5 text-sm">
          {competence.components.map((ce) => (
            <li key={ce.id}>
              <span className="font-mono">{ce.code}</span> {ce.text}
              <SourceBadge source={ce.source} />
              {canEdit && (
                <ElementControls
                  name={`la CE ${ce.code}`}
                  local={ce.source === "local"}
                  fields={codeText(ce.source === "local")}
                  initial={{ code: ce.code, text: ce.text }}
                  onSave={(v) => v1ReferentialComponentsPartialUpdate(ce.id, codeTextPatch(ce.source === "local", v))}
                  onDelete={() => v1ReferentialComponentsDestroy(ce.id)}
                />
              )}
            </li>
          ))}
        </ul>
      )}
      {canEdit && (
        <AddElement
          label="Ajouter une composante essentielle"
          fields={codeText(true)}
          onCreate={(v) => v1ReferentialComponentsCreate({ competence: competence.uuid, code: text(v, "code"), text: text(v, "text") })}
        />
      )}

      {(canEdit || competence.professional_situations.length > 0) && (
        <>
          <h4 className="mt-3 font-semibold">Situations professionnelles</h4>
          {competence.professional_situations.length === 0 ? (
            <p className="text-sm text-slate-600">Aucune pour l'instant.</p>
          ) : (
            <ul className="list-disc pl-5 text-sm">
              {competence.professional_situations.map((sp) => (
                <li key={sp.uuid}>
                  <span className="font-mono">{sp.code}</span> {sp.text}
                  <SourceBadge source={sp.source} />
                  {canEdit && (
                    <ElementControls
                      name={`la situation professionnelle ${sp.code}`}
                      local={sp.source === "local"}
                      fields={codeText(sp.source === "local")}
                      initial={{ code: sp.code, text: sp.text }}
                      onSave={(v) => v1ReferentialProfessionalSituationsPartialUpdate(sp.uuid, codeTextPatch(sp.source === "local", v))}
                      onDelete={() => v1ReferentialProfessionalSituationsDestroy(sp.uuid)}
                    />
                  )}
                </li>
              ))}
            </ul>
          )}
          {canEdit && (
            <AddElement
              label="Ajouter une situation professionnelle"
              fields={codeText(true)}
              onCreate={(v) =>
                v1ReferentialProfessionalSituationsCreate({ competence: competence.uuid, code: text(v, "code"), text: text(v, "text") })
              }
            />
          )}
        </>
      )}

      {competence.levels.map((level) => (
        <section key={level.uuid} className="mt-3">
          <h4 className="font-semibold">
            Niveau {level.number}
            {level.name ? ` : ${level.name}` : ""}
            <SourceBadge source={level.source} />
          </h4>
          {canEdit && (
            <ElementControls
              name={`le niveau ${level.number}`}
              local={level.source === "local"}
              fields={[{ name: "name", label: "Intitulé du niveau", required: false }]}
              initial={{ name: level.name ?? "" }}
              onSave={(v) => v1ReferentialLevelsPartialUpdate(level.uuid, { name: text(v, "name") })}
              onDelete={() => v1ReferentialLevelsDestroy(level.uuid)}
            />
          )}
          <ul className="list-disc pl-5 text-sm">
            {level.outcomes.map((ac) => (
              <li key={ac.uuid}>
                <span className="font-mono">{ac.code}</span> {ac.text}
                <SourceBadge source={ac.source} />
                {canEdit && (
                  <ElementControls
                    name={`l'AC ${ac.code}`}
                    local={ac.source === "local"}
                    fields={codeText(ac.source === "local")}
                    initial={{ code: ac.code, text: ac.text }}
                    onSave={(v) => v1ReferentialOutcomesPartialUpdate(ac.uuid, codeTextPatch(ac.source === "local", v))}
                    onDelete={() => v1ReferentialOutcomesDestroy(ac.uuid)}
                  />
                )}
              </li>
            ))}
          </ul>
          {canEdit && (
            <AddElement
              label={`Ajouter un AC au niveau ${level.number}`}
              fields={codeText(true)}
              onCreate={(v) => v1ReferentialOutcomesCreate({ level: level.uuid, code: text(v, "code"), text: text(v, "text") })}
            />
          )}
        </section>
      ))}
      {canEdit && competence.levels.length < 3 && (
        <AddElement
          label="Ajouter un niveau"
          fields={[
            { name: "number", label: "Niveau (année de BUT, 1 à 3)", number: true },
            { name: "name", label: "Intitulé du niveau", required: false },
          ]}
          onCreate={(v) => v1ReferentialLevelsCreate({ competence: competence.uuid, number: num(v, "number"), name: text(v, "name") })}
        />
      )}
    </article>
  );
}
