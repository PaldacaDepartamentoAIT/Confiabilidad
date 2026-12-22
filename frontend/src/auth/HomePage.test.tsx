import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import type { ActiveSessionItem, SessionInfo } from "../api/auth";
import { createClient, type TermsStatus } from "../api/client";
import { LiveAnnouncer } from "../components/LiveAnnouncer";
import { createI18n } from "../i18n";
import { HomePage } from "./HomePage";
import { createTokenStorage } from "./tokenStorage";
import { UserProvider } from "./UserProvider";

const SESSION: SessionInfo = {
  user: { email: "ana@empresa.com", name: "Ana García", is_superuser: true },
  terms_status: "accepted",
  terms: null,
};

const PLAIN_SESSION: SessionInfo = {
  user: { email: "luis@empresa.com", name: "Luis Vega", is_superuser: false },
  terms_status: "accepted",
  terms: null,
};

const TWO_SESSIONS: ActiveSessionItem[] = [
  {
    id: 10,
    ip: "192.0.2.10",
    user_agent: "Chrome/130",
    created_at: "2026-11-19T10:00:00Z",
    last_seen_at: "2026-11-19T12:00:00Z",
    is_current: true,
  },
  {
    id: 20,
    ip: "198.51.100.5",
    user_agent: "Tauri/2.0",
    created_at: "2026-11-18T08:00:00Z",
    last_seen_at: "2026-11-19T09:00:00Z",
    is_current: false,
  },
];

const THREE_SESSIONS: ActiveSessionItem[] = [
  ...TWO_SESSIONS,
  { ...TWO_SESSIONS[1], id: 30, ip: "203.0.113.9", user_agent: "Firefox/131" },
];

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

function renderHome(
  fetcher: typeof fetch,
  callbacks: {
    onLoggedOut?: () => void;
    onTermsRequired?: (s: TermsStatus) => void;
    onSessionLoaded?: (s: SessionInfo) => void;
  } = {},
  session: SessionInfo = SESSION,
) {
  const i18n = createI18n("es");
  const storage = createTokenStorage(null);
  storage.set("tok-home");
  const client = createClient({
    kind: "app",
    appBaseUrl: "",
    language: () => i18n.language,
    fetch: fetcher,
    tokenStorage: storage,
  });
  render(
    <I18nextProvider i18n={i18n}>
      <UserProvider sessionUser={session.user}>
        <LiveAnnouncer>
          <HomePage
            client={client}
            session={session}
            tokenStorage={storage}
            onLoggedOut={callbacks.onLoggedOut}
            onTermsRequired={callbacks.onTermsRequired}
            onSessionLoaded={callbacks.onSessionLoaded}
          />
        </LiveAnnouncer>
      </UserProvider>
    </I18nextProvider>,
  );
  return { storage };
}

beforeEach(() => window.history.pushState(null, "", "/"));

test("muestra usuario y sesiones activas, permite marcar y cerrar una sesión y desactiva seleccionar todo si queda solo la actual", async () => {
  const user = userEvent.setup();
  let releaseSessions!: (r: Response) => void;
  renderHome((url) =>
    String(url).split("?")[0].endsWith("/sessions")
      ? new Promise((resolve) => (releaseSessions = resolve))
      : Promise.resolve(json(200, { result: "revoked" })),
  );

  const sessionsBlock = screen
    .getByRole("heading", { name: "Sesiones activas" })
    .closest("[data-ui='block']") as HTMLElement;
  expect(sessionsBlock).toHaveAttribute("aria-busy", "true");
  releaseSessions(json(200, { sessions: TWO_SESSIONS }));

  expect(await screen.findByRole("combobox", { name: "Ana García" })).toBeInTheDocument();
  expect(screen.getByText("Sesión iniciada como Ana García (ana@empresa.com)")).toBeInTheDocument();
  expect(await screen.findByText("192.0.2.10")).toBeInTheDocument();
  expect(sessionsBlock).not.toHaveAttribute("aria-busy");
  expect(screen.getByText("Sesión actual")).toBeInTheDocument();
  expect(screen.queryByRole("checkbox", { name: /Chrome\/130/ })).not.toBeInTheDocument();

  await user.click(screen.getByRole("checkbox", { name: "Seleccionar sesión Tauri/2.0" }));
  const bar = screen.getByRole("region", { name: "1 seleccionada" });
  const revoke = within(bar).getByRole("button", { name: "Cerrar sesión" });
  expect(revoke).toHaveAttribute("data-ui", "icon-button");
  await user.click(revoke);

  expect(screen.queryByText("198.51.100.5")).not.toBeInTheDocument();
  expect(screen.getByRole("checkbox", { name: "Cerrar todas las demás sesiones" })).toBeDisabled();
});

test("selecciona todas las demás sesiones desde la cabecera y limpia cliente al cerrar la actual aunque falle la red", async () => {
  let loggedOut = false;
  const user = userEvent.setup();
  const { storage } = renderHome(
    (url) => {
      const path = String(url).split("?")[0];
      if (path.endsWith("/sessions"))
        return Promise.resolve(json(200, { sessions: THREE_SESSIONS }));
      if (path.endsWith("/sessions/revoke-others")) {
        return Promise.resolve(json(200, { result: "revoked", revoked_count: 2 }));
      }
      return Promise.reject(new TypeError("offline"));
    },
    { onLoggedOut: () => (loggedOut = true) },
  );

  expect(await screen.findByText("198.51.100.5")).toBeInTheDocument();
  await user.click(screen.getByRole("checkbox", { name: "Cerrar todas las demás sesiones" }));
  const bar = screen.getByRole("region", { name: "2 seleccionadas" });
  await user.click(within(bar).getByRole("button", { name: "Cerrar sesión" }));
  expect(screen.queryByText("198.51.100.5")).not.toBeInTheDocument();
  expect(screen.queryByText("203.0.113.9")).not.toBeInTheDocument();

  await user.click(screen.getByRole("combobox", { name: "Ana García" }));
  await user.click(screen.getByRole("menuitem", { name: "Cerrar sesión" }));
  expect(storage.get()).toBeNull();
  expect(loggedOut).toBe(true);
  expect(window.location.pathname).toBe("/login");
});

test("redirige a /terms ante 403 terms_required y a /login ante 401 al consultar o revocar", async () => {
  const user = userEvent.setup();
  const termsEvents: TermsStatus[] = [];
  renderHome(
    () =>
      Promise.resolve(
        json(403, { code: "terms_required", terms_status: "not_accepted", message: "x" }),
      ),
    { onTermsRequired: (status) => termsEvents.push(status) },
  );
  await waitFor(() => expect(window.location.pathname).toBe("/terms"));
  expect(termsEvents).toEqual(["not_accepted"]);

  window.history.pushState(null, "", "/");
  let loggedOut = false;
  renderHome(
    (url) =>
      Promise.resolve(
        String(url).split("?")[0].endsWith("/sessions")
          ? json(200, { sessions: TWO_SESSIONS })
          : json(401, { code: "unauthenticated", message: "x" }),
      ),
    { onLoggedOut: () => (loggedOut = true) },
  );
  await user.click(await screen.findByRole("checkbox", { name: "Seleccionar sesión Tauri/2.0" }));
  await user.click(
    within(screen.getByRole("region", { name: "1 seleccionada" })).getByRole("button", {
      name: "Cerrar sesión",
    }),
  );
  expect(loggedOut).toBe(true);
  expect(window.location.pathname).toBe("/login");
});

test("redirige a /profile sin pedir sesiones cuando la cuenta no es superadministradora", async () => {
  const calls: string[] = [];
  renderHome(
    (url) => {
      calls.push(String(url).split("?")[0]);
      return Promise.resolve(json(200, { sessions: TWO_SESSIONS }));
    },
    {},
    PLAIN_SESSION,
  );

  await waitFor(() => expect(window.location.pathname).toBe("/profile"));
  expect(calls).toEqual([]);
  expect(screen.queryByRole("link", { name: "Sesiones" })).not.toBeInTheDocument();
});

test("ante 403 superuser_required redirige a /profile y actualiza la sesión", async () => {
  const loaded: SessionInfo[] = [];
  renderHome(
    (url) =>
      String(url).split("?")[0].endsWith("/session")
        ? Promise.resolve(json(200, PLAIN_SESSION))
        : Promise.resolve(json(403, { code: "superuser_required", message: "x" })),
    { onSessionLoaded: (s) => loaded.push(s) },
  );

  await waitFor(() => expect(window.location.pathname).toBe("/profile"));
  expect(loaded).toEqual([PLAIN_SESSION]);
});

test("muestra skeleton en subtítulo y tabla mientras llegan session y sessions sin prop previo", async () => {
  const i18n = createI18n("es");
  let releaseSession!: (r: Response) => void;
  const client = createClient({
    kind: "app",
    appBaseUrl: "",
    language: () => "es",
    fetch: (url) =>
      String(url).split("?")[0].endsWith("/session")
        ? new Promise((resolve) => (releaseSession = resolve))
        : Promise.resolve(json(200, { sessions: TWO_SESSIONS })),
  });
  const { container } = render(
    <I18nextProvider i18n={i18n}>
      <LiveAnnouncer>
        <HomePage client={client} />
      </LiveAnnouncer>
    </I18nextProvider>,
  );

  expect(container.querySelectorAll(".is-loading .skel-line")).toHaveLength(1);
  expect(
    screen.getByRole("heading", { name: "Sesiones activas" }).closest("[data-ui='block']"),
  ).toHaveAttribute("aria-busy", "true");
  releaseSession(json(200, SESSION));
  expect(
    await screen.findByText("Sesión iniciada como Ana García (ana@empresa.com)"),
  ).toBeInTheDocument();
  expect(await screen.findByText("192.0.2.10")).toBeInTheDocument();
  expect(container.querySelectorAll(".is-loading")).toHaveLength(0);
});
