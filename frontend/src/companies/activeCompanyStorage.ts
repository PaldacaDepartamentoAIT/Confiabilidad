export const ACTIVE_COMPANY_STORAGE_KEY = "confiabilidad.activeCompanyId";

export function readActiveCompanyId(): number | null {
  try {
    const raw = window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY);
    if (!raw) return null;
    const parsed = Number(raw);
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
  } catch {
    return null;
  }
}

export function writeActiveCompanyId(id: number | null): void {
  try {
    if (id === null) {
      window.localStorage.removeItem(ACTIVE_COMPANY_STORAGE_KEY);
    } else {
      window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, String(id));
    }
  } catch {
    // Algunos contextos embebidos restringen localStorage.
  }
}
