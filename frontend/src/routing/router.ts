import { useSyncExternalStore } from "react";

// Enrutador mínimo con la API de historial (D-08): unas pocas rutas no justifican una dependencia.
export type Location = {
  path: string;
  hash: string;
};

export type NavigationGuard = (to: string) => boolean;

const CHANGE = "popstate";
const guards = new Set<NavigationGuard>();
let lastLocation = "";
let blockedAction: { to: string; beforeCommit?: () => void } | null = null;

export function registerNavigationGuard(guard: NavigationGuard): () => void {
  if (typeof window !== "undefined" && guards.size === 0) {
    lastLocation = snapshot();
  }
  guards.add(guard);
  return () => {
    guards.delete(guard);
  };
}

export function canNavigate(to: string): boolean {
  for (const guard of guards) {
    if (!guard(to)) return false;
  }
  return true;
}

export function clearBlockedNavigation(): void {
  blockedAction = null;
}

if (typeof window !== "undefined") {
  lastLocation = window.location.pathname + window.location.hash;
  window.addEventListener(CHANGE, (event) => {
    const next = snapshot();
    if (next === lastLocation) return;
    if (guards.size > 0 && !canNavigate(next)) {
      blockedAction = null;
      event.stopImmediatePropagation();
      window.history.pushState(null, "", lastLocation);
      return;
    }
    blockedAction = null;
    lastLocation = next;
  });
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener(CHANGE, onChange);
  window.addEventListener("hashchange", onChange);
  return () => {
    window.removeEventListener(CHANGE, onChange);
    window.removeEventListener("hashchange", onChange);
  };
}

// La instantánea es una cadena para que React la compare por valor y no vuelva a pintar sin cambios.
function snapshot(): string {
  return window.location.pathname + window.location.hash;
}

export function useLocation(): Location {
  const current = useSyncExternalStore(subscribe, snapshot);
  const separator = current.indexOf("#");
  if (separator === -1) return { path: current, hash: "" };
  return { path: current.slice(0, separator), hash: current.slice(separator + 1) };
}

export function navigate(to: string, beforeCommit?: () => void): void {
  if (to === snapshot()) {
    beforeCommit?.();
    return;
  }
  if (!canNavigate(to)) {
    blockedAction = beforeCommit ? { to, beforeCommit } : null;
    return;
  }
  if (beforeCommit) {
    blockedAction = null;
    beforeCommit();
  } else if (blockedAction && blockedAction.to === to) {
    const action = blockedAction.beforeCommit;
    blockedAction = null;
    action?.();
  } else {
    blockedAction = null;
  }
  window.history.pushState(null, "", to);
  lastLocation = snapshot();
  window.dispatchEvent(new PopStateEvent(CHANGE));
}

export function matchRoute<Route extends string>(
  path: string,
  routes: readonly Route[],
  fallback: Route,
): Route {
  return routes.find((route) => route === path) ?? fallback;
}
