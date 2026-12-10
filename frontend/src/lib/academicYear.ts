/** Année universitaire en cours (« 2026-2027 ») : à partir d'août, celle qui commence. */
export function currentAcademicYear(today: Date = new Date()): string {
  const start = today.getMonth() >= 7 ? today.getFullYear() : today.getFullYear() - 1;
  return `${start}-${start + 1}`;
}
