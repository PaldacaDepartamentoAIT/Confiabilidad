export const ACTIVE_COMPANY_STORAGE_KEY = "confiabilidad.activeCompanyId";
export const ACTIVE_COMPANY_NAME_STORAGE_KEY = "confiabilidad.activeCompanyName";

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
      window.localStorage.removeItem(ACTIVE_COMPANY_NAME_STORAGE_KEY);
    } else {
      window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, String(id));
    }
  } catch {
    // Algunos contextos embebidos restringen localStorage.
  }
}

export function readActiveCompanyName(): string | null {
  try {
    const raw = window.localStorage.getItem(ACTIVE_COMPANY_NAME_STORAGE_KEY);
    return raw && raw.trim() ? raw : null;
  } catch {
    return null;
  }
}

export function writeActiveCompanyName(name: string | null): void {
  try {
    if (!name || !name.trim()) {
      window.localStorage.removeItem(ACTIVE_COMPANY_NAME_STORAGE_KEY);
    } else {
      window.localStorage.setItem(ACTIVE_COMPANY_NAME_STORAGE_KEY, name);
    }
  } catch {
    // Algunos contextos embebidos restringen localStorage.
  }
}
