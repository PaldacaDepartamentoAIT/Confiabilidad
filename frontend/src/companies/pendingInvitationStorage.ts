export const PENDING_INVITATION_STORAGE_KEY = "confiabilidad.pendingInvitationToken";

let memoryToken: string | null = null;

export function readPendingInvitation(): string | null {
  try {
    const raw = window.sessionStorage.getItem(PENDING_INVITATION_STORAGE_KEY);
    if (raw && raw.trim()) return raw.trim();
  } catch {
    // Respaldo en memoria si sessionStorage no está disponible.
  }
  return memoryToken;
}

export function writePendingInvitation(token: string | null): void {
  const cleaned = token?.trim() || null;
  memoryToken = cleaned;
  try {
    if (cleaned === null) {
      window.sessionStorage.removeItem(PENDING_INVITATION_STORAGE_KEY);
    } else {
      window.sessionStorage.setItem(PENDING_INVITATION_STORAGE_KEY, cleaned);
    }
  } catch {
    // Conserva el valor en memoria si sessionStorage no está disponible.
  }
}

export function clearPendingInvitation(): void {
  writePendingInvitation(null);
}
