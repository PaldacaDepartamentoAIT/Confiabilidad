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
let restoring = false;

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

if (typeof window !== "undefined") {
  lastLocation = window.location.pathname + window.location.hash;
  window.addEventListener(CHANGE, (event) => {
    if (restoring) {
      restoring = false;
      return;
    }
    const next = snapshot();
    if (next === lastLocation) return;
    if (guards.size > 0 && !canNavigate(next)) {
      event.stopImmediatePropagation();
      restoring = true;
      window.history.pushState(null, "", lastLocation);
      return;
    }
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

export function navigate(to: string): void {
  if (!canNavigate(to)) return;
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
