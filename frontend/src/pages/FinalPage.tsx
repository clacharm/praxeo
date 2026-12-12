import { Link, useParams } from "react-router";

import { FinalDocument } from "../components/finals/FinalDocument";
import { usePageTitle } from "../hooks/usePageTitle";
import { useV1FinalsRetrieve } from "../lib/api/generated/endpoints/v1/v1";

/** Le PAÉ final d'un étudiant, tel que l'équipe le lit. */
export default function FinalPage() {
  const { uuid = "" } = useParams();
  const final = useV1FinalsRetrieve(uuid);
  const name = final.data ? `${final.data.student.first_name} ${final.data.student.last_name}` : null;
  usePageTitle(name ? `PAÉ final de ${name}` : "PAÉ final");
  return (
    <section className="space-y-4">
      <p>
        <Link to="/pae-final" className="text-sm underline">
          ← PAÉ finaux
        </Link>
      </p>
      {final.isError && <p role="alert">Ce PAÉ final est introuvable.</p>}
      {!final.data && !final.isError && <p role="status">Chargement…</p>}
      {final.data && <FinalDocument final={final.data} showStudent />}
    </section>
  );
}
