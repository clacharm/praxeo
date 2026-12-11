import { useState } from "react";

import { errorPayload, http } from "../../lib/http";
import { attachmentName, saveBlob } from "../../lib/download";

/** Télécharge le PAÉ en PDF ; la conversion prend quelques secondes et peut échouer (service absent). */
export function PdfExport({ portfolio }: { portfolio: string }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const response = await http.request<Blob>({
        method: "GET",
        url: `/api/v1/portfolios/${portfolio}/export/`,
        params: { as: "pdf" },
        responseType: "blob",
      });
      saveBlob(response.data, attachmentName(response.headers?.["content-disposition"], "pae.pdf"));
    } catch (failure) {
      const payload = errorPayload<Blob>(failure);
      const detail = payload instanceof Blob ? await detailOf(payload) : undefined;
      setError(detail ?? "Impossible de produire le PDF.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" onClick={download} disabled={busy} className="text-praxeo-700 underline disabled:opacity-60">
        {busy ? "PDF en préparation…" : "document PDF"}
      </button>
      {error && (
        <span role="alert" className="text-red-700">
          {error}
        </span>
      )}
    </>
  );
}

async function detailOf(blob: Blob): Promise<string | undefined> {
  try {
    const body: unknown = JSON.parse(await blob.text());
    return typeof body === "object" && body !== null && "detail" in body && typeof body.detail === "string" ? body.detail : undefined;
  } catch {
    return undefined;
  }
}
