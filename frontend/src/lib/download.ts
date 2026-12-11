/** Nom de fichier annoncé par ``Content-Disposition: attachment; filename="…"``. */
export function attachmentName(header: unknown, fallback: string): string {
  const match = typeof header === "string" ? /filename="([^"]+)"/.exec(header) : null;
  return match?.[1] ?? fallback;
}

/** Enregistre un contenu reçu par l'API comme un téléchargement du navigateur. */
export function saveBlob(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}
