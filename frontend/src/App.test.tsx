import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import { App, redirectFor } from "./App";
import type { SessionInfo } from "./api/auth";
import { createClient } from "./api/client";
import { ACTIVE_COMPANY_STORAGE_KEY } from "./companies/activeCompanyStorage";
import {
  clearPendingInvitation,
  readPendingInvitation,
  writePendingInvitation,
} from "./companies/pendingInvitationStorage";
import { createI18n } from "./i18n";
import { LANGUAGE_STORAGE_KEY, type LanguageStorage } from "./i18n/language";
import { navigate } from "./routing/router";

test.each([
  ["es", "Confiabilidad", "Vista previa de los componentes"],
  ["pt-BR", "Confiabilidade", "Prévia dos componentes"],
  ["en", "Reliability", "Preview of the shared components"],
])("renders the application in %s", (language, heading, intro) => {
  window.history.replaceState(null, "", "/showcase");
  render(
    <I18nextProvider i18n={createI18n(language)}>
      <App />
    </I18nextProvider>,
  );

  expect(screen.getByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
  expect(screen.getByText(intro, { exact: false })).toBeInTheDocument();
  expect(document.documentElement.lang).toBe(language);
  window.history.replaceState(null, "", "/");
});

test("switches the whole page language from the keyboard and remembers it", async () => {
  window.history.replaceState(null, "", "/showcase");
  const user = userEvent.setup();
  const values = new Map<string, string>();
  const storage: LanguageStorage = {
    getItem: (key) => values.get(key) ?? null,
    setItem: (key, value) => void values.set(key, value),
    removeItem: (key) => void values.delete(key),
  };
  render(
    <I18nextProvider i18n={createI18n("es")}>
      <App storage={storage} />
    </I18nextProvider>,
  );

  await user.tab();
  await user.tab();
  await user.tab();
  await user.tab();
  await user.keyboard("{Enter}");

  const portuguese = screen.getByRole("button", { name: "Português (Brasil)" });
  expect(screen.getByRole("heading", { level: 1, name: "Confiabilidade" })).toBeInTheDocument();
  expect(document.documentElement.lang).toBe("pt-BR");
  expect(document.title).toBe("Confiabilidade — Componentes");
  expect(portuguese).toHaveFocus();
  expect(storage.getItem(LANGUAGE_STORAGE_KEY)).toBe("pt-BR");
  window.history.replaceState(null, "", "/");
});

test("shows the sample page at /showcase", () => {
  window.history.replaceState(null, "", "/showcase");
  render(
    <I18nextProvider i18n={createI18n("en")}>
      <App />
    </I18nextProvider>,
  );

  expect(screen.getByRole("heading", { level: 1, name: "Reliability" })).toBeInTheDocument();
  window.history.replaceState(null, "", "/");
});

const answers: Record<string, unknown> = {
  options: {
    countries: ["ES"],
    terms: { version: "1", locale: "en", content: "T" },
    marketing: null,
  },
  status: { code_expires_in: 900, resend_in: 60, resends_left: 5, locked: false, expired: false },
  session: {
    user: { email: "ana@example.com", name: "Ana", is_superuser: true },
    terms_status: "accepted",
    terms: null,
  },
  profile: { email: "ana@example.com", name: "Ana", birthdate: "1991-03-04", country: "ES" },
  sessions: { sessions: [] },
};

function fakeClient(
  sessionResponse: { status: number; body: unknown } = { status: 200, body: answers.session },
) {
  const fetcher = (url: RequestInfo | URL) => {
    const route = String(url).split("?")[0].split("/").pop() ?? "";
    if (route === "session") {
      return Promise.resolve(
        new Response(JSON.stringify(sessionResponse.body), { status: sessionResponse.status }),
      );
    }
    if (route === "profile") {
      if (sessionResponse.status !== 200) {
        return Promise.resolve(
          new Response(JSON.stringify(sessionResponse.body), { status: sessionResponse.status }),
        );
      }
      const terms = (sessionResponse.body as { terms_status?: string }).terms_status;
      if (terms && terms !== "accepted") {
        return Promise.resolve(
          new Response(JSON.stringify({ code: "terms_required", terms_status: terms }), {
            status: 403,
          }),
        );
      }
    }
    return Promise.resolve(new Response(JSON.stringify(answers[route] ?? {}), { status: 200 }));
  };
  return createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => "en",
    fetch: fetcher as typeof fetch,
  });
}

const UNAUTH = { status: 401, body: { code: "unauthenticated", message: "x" } };
const PENDING_TERMS = {
  status: 200,
  body: {
    ...(answers.session as object),
    terms_status: "not_accepted",
    terms: { version: "1", locale: "en", content: "T" },
  },
};
const PLAIN = {
  status: 200,
  body: {
    user: { email: "luis@example.com", name: "Luis", is_superuser: false },
    terms_status: "accepted",
    terms: null,
  },
};
const PENDING_TERMS_PLAIN = {
  status: 200,
  body: {
    user: { email: "luis@example.com", name: "Luis", is_superuser: false },
    terms_status: "not_accepted",
    terms: { version: "1", locale: "en", content: "T" },
  },
};
const renderApp = (client?: ReturnType<typeof fakeClient>) =>
  render(
    <I18nextProvider i18n={createI18n("en")}>
      <App client={client} />
    </I18nextProvider>,
  );

const ROUTE_CASES = [
  ["/", undefined, null, "Sessions"],
  ["/profile", undefined, null, "My profile"],
  ["/ruta-que-no-existe", undefined, null, "Sessions"],
  ["/showcase", undefined, null, "Reliability"],
  ["/login", UNAUTH, null, "Sign in"],
  ["/terms", PENDING_TERMS, null, "Pending terms and conditions"],
  ["/register", UNAUTH, null, "Create your account"],
  ["/register/continue#pid-1", UNAUTH, null, "Enter the verification code"],
  ["/register/done", UNAUTH, null, "Account created"],
  ["/password-reset", UNAUTH, null, "Reset your password"],
  ["/password-reset/continue#pid-1", UNAUTH, null, "Enter the verification code"],
  ["/password-reset/continue#pid-1", undefined, null, "Enter the verification code"],
  ["/password-reset/done", UNAUTH, null, "Password reset"],
  ["/password-reset/done", undefined, null, "Password reset"],
  ["/", UNAUTH, "/login", "Sign in"],
  ["/profile", UNAUTH, "/login", "Sign in"],
  ["/terms", UNAUTH, "/login", "Sign in"],
  ["/login", undefined, "/", "Sessions"],
  ["/register", undefined, "/", "Sessions"],
  ["/password-reset", undefined, "/", "Sessions"],
  ["/login", PENDING_TERMS, "/terms", "Pending terms and conditions"],
  ["/register", PENDING_TERMS, "/terms", "Pending terms and conditions"],
  ["/password-reset", PENDING_TERMS, "/terms", "Pending terms and conditions"],
  ["/", PENDING_TERMS, "/terms", "Pending terms and conditions"],
  ["/profile", PENDING_TERMS, "/terms", "Pending terms and conditions"],
  ["/terms", undefined, "/", "Sessions"],
  ["/", PLAIN, "/profile", "My profile"],
  ["/login", PLAIN, "/profile", "My profile"],
  ["/register", PLAIN, "/profile", "My profile"],
  ["/password-reset", PLAIN, "/profile", "My profile"],
  ["/terms", PLAIN, "/profile", "My profile"],
  ["/login", PENDING_TERMS_PLAIN, "/terms", "Pending terms and conditions"],
] as const;

test.each(ROUTE_CASES)(
  "renders or redirects %s according to session and terms",
  async (from, sessionReply, target, heading) => {
    window.history.replaceState(null, "", from);
    document.cookie = "csrftoken=token";
    renderApp(fakeClient(sessionReply));
    expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeInTheDocument();
    if (target) expect(window.location.pathname).toBe(target);
    window.history.replaceState(null, "", "/");
    document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  },
);

test("redirectFor aplica el permiso de superadministrador sin pasar por la pantalla de sesiones", () => {
  const superSession = answers.session as SessionInfo;
  const plainSession: SessionInfo = {
    ...superSession,
    user: { ...superSession.user, is_superuser: false },
  };

  expect(redirectFor("/login", superSession)).toBe("/");
  expect(redirectFor("/register", superSession)).toBe("/");
  expect(redirectFor("/password-reset", superSession)).toBe("/");
  expect(redirectFor("/terms", superSession)).toBe("/");
  expect(redirectFor("/login", plainSession)).toBe("/profile");
  expect(redirectFor("/register", plainSession)).toBe("/profile");
  expect(redirectFor("/password-reset", plainSession)).toBe("/profile");
  expect(redirectFor("/terms", plainSession)).toBe("/profile");
  expect(redirectFor("/login", { ...plainSession, terms_status: "not_accepted" })).toBe("/terms");
  expect(redirectFor("/", plainSession)).toBe(null);
  expect(redirectFor("/login", null)).toBe(null);
});

test("moving between screens does not reload the page, keeps the bar and fades out then in", async () => {
  window.history.replaceState(null, "", "/register/done");
  const { container } = renderApp(fakeClient(UNAUTH));
  await screen.findByRole("heading", { level: 1, name: "Account created" });
  const barBefore = screen.getByRole("banner");
  const content = container.querySelector(".public-content");
  expect(content).not.toHaveClass("route-out", "route-in");

  act(() => navigate("/register"));
  expect(content).toHaveClass("route-out");
  expect(
    await screen.findByRole("heading", { level: 1, name: "Create your account" }),
  ).toBeVisible();
  expect(screen.getByRole("banner")).toBe(barBefore);
  expect(container.querySelector(".public-content")).toHaveClass("route-in");
  window.history.replaceState(null, "", "/");
});

test("navigates from home sidebar to /profile keeping user button visible and updates name live", async () => {
  window.history.replaceState(null, "", "/");
  let releaseProfile!: (r: Response) => void;
  const user = userEvent.setup();
  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => "en",
    fetch: ((url: RequestInfo | URL, init?: RequestInit) => {
      const route = String(url).split("?")[0].split("/").pop() ?? "";
      if (route === "profile" && init?.method === "PATCH") {
        return Promise.resolve(
          new Response(JSON.stringify({ ...(answers.profile as object), name: "Ana Updated" }), {
            status: 200,
          }),
        );
      }
      if (route === "profile") return new Promise((resolve) => (releaseProfile = resolve));
      return Promise.resolve(new Response(JSON.stringify(answers[route] ?? {}), { status: 200 }));
    }) as typeof fetch,
  });
  renderApp(client);
  await screen.findByRole("heading", { level: 1, name: "Sessions" });
  expect(await screen.findByRole("combobox", { name: "Ana" })).toBeInTheDocument();
  act(() => screen.getByRole("button", { name: "Collapse menu" }).click());
  expect(screen.getByRole("complementary", { name: "Main menu" })).toHaveClass("collapsed");
  act(() => screen.getByRole("link", { name: "Profile" }).click());
  expect(await screen.findByRole("heading", { level: 1, name: "My profile" })).toBeInTheDocument();
  expect(screen.getByRole("complementary", { name: "Main menu" })).toHaveClass("collapsed");
  expect(screen.getByRole("combobox", { name: "Ana" })).toBeInTheDocument();
  releaseProfile(new Response(JSON.stringify(answers.profile), { status: 200 }));
  await screen.findByLabelText("Email");
  await user.click(screen.getByRole("combobox", { name: "Profile actions" }));
  await user.click(screen.getByRole("option", { name: "Edit" }));
  const nameInput = screen.getByRole("textbox", { name: "Full name" });
  await user.clear(nameInput);
  await user.type(nameInput, "Ana Updated");
  await user.click(screen.getByRole("button", { name: "Save changes" }));
  expect(await screen.findByRole("combobox", { name: "Ana Updated" })).toBeInTheDocument();
  expect(
    screen.getByText("Your personal information has been updated.").closest('[data-ui="toast"]'),
  ).toBeInTheDocument();
  expect(window.location.pathname).toBe("/profile");
  window.history.replaceState(null, "", "/");
});

test("without a given client, the screens use the one built from the environment", async () => {
  window.history.replaceState(null, "", "/register");
  const fetchSpy = vi.spyOn(window, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
  render(
    <I18nextProvider i18n={createI18n("en")}>
      <App />
    </I18nextProvider>,
  );

  expect(await screen.findByText(/Could not connect/)).toBeInTheDocument();
  expect(String(fetchSpy.mock.calls[0][0])).toBe(
    "/api/browser/v1/registration/options?language=en",
  );
  fetchSpy.mockRestore();
  window.history.replaceState(null, "", "/");
});

test("completing password reset drops active App session and /password-reset/done survives reload", async () => {
  const user = userEvent.setup();
  const jsonReply = (status: number, body: unknown) =>
    Promise.resolve(new Response(JSON.stringify(body), { status }));
  let loggedOut = false;
  window.history.replaceState(null, "", "/");
  document.cookie = "csrftoken=token";
  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => "en",
    fetch: ((url: RequestInfo | URL) => {
      const route = String(url).split("?")[0].split("/").pop() ?? "";
      if (route === "logout") {
        loggedOut = true;
        return jsonReply(200, { result: "logged_out" });
      }
      if (route === "session" && loggedOut) return jsonReply(401, UNAUTH.body);
      if (route === "verify") return jsonReply(200, { result: "verified" });
      if (route === "complete") return jsonReply(200, { result: "password_reset" });
      return jsonReply(200, answers[route] ?? {});
    }) as typeof fetch,
  });

  renderApp(client);
  expect(await screen.findByRole("heading", { level: 1, name: "Sessions" })).toBeInTheDocument();

  act(() => navigate("/password-reset/continue#pid-1"));
  await user.type(await screen.findByLabelText(/^Verification code/), "654321");
  await user.click(screen.getByRole("button", { name: "Verify" }));
  await user.type(await screen.findByLabelText(/^New password/), "turbina-compresor-7");
  await user.click(screen.getByRole("button", { name: "Reset password" }));

  expect(await screen.findByRole("heading", { level: 1, name: "Password reset" })).toBeVisible();
  expect(window.location.pathname).toBe("/password-reset/done");

  act(() => navigate("/"));
  expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
  window.history.replaceState(null, "", "/");
  document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
});

test("renders /companies/new and /company routes", async () => {
  window.history.replaceState(null, "", "/companies/new");
  const client = createClient({
    kind: "app",
    appBaseUrl: "",
    language: () => "en",
    fetch: async () => new Response(JSON.stringify({ companies: [] }), { status: 200 }),
  });

  render(
    <I18nextProvider i18n={createI18n("en")}>
      <App client={client} />
    </I18nextProvider>,
  );

  expect(
    await screen.findByRole("heading", { level: 1, name: "Create organization" }),
  ).toBeVisible();
  act(() => navigate("/company"));
  expect(await screen.findByText("No active organization")).toBeVisible();
  window.history.replaceState(null, "", "/");
});

function companyAppClient(requestedUrls: string[]) {
  const json = (body: unknown, status = 200) =>
    Promise.resolve(new Response(JSON.stringify(body), { status }));
  const detail = {
    id: 5,
    name: "Planta Norte",
    description: "# Resumen",
    members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
  };
  return createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => "en",
    fetch: ((url: RequestInfo | URL) => {
      const path = String(url).split("?")[0];
      requestedUrls.push(path);
      if (path.endsWith("/companies"))
        return json({ companies: [{ id: 5, name: "Planta Norte", role: "owner" }] });
      if (path.endsWith("/companies/5")) return json(detail);
      if (/\/companies\/\d+$/.test(path)) return json({ code: "not_found" }, 404);
      return json(answers[path.split("/").pop() ?? ""] ?? {});
    }) as typeof fetch,
  });
}

test.each([
  ["/profile", "5", true],
  ["/profile", "999", false],
  ["/company/description", "5", true],
  ["/companies/new", "999", false],
] as const)(
  "loads session and companies on direct reload of %s (active=%s)",
  async (startPath, storedId, valid) => {
    const user = userEvent.setup();
    window.localStorage.clear();
    window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, storedId);
    window.history.replaceState(null, "", startPath);
    const urls: string[] = [];

    renderApp(companyAppClient(urls));

    await waitFor(() => expect(urls.some((u) => u.endsWith("/companies"))).toBe(true));
    if (valid) {
      expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("5");
    } else {
      await waitFor(() =>
        expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBeNull(),
      );
      expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    }

    await user.click(await screen.findByRole("combobox", { name: "Ana" }));
    await user.click(screen.getByRole("menuitem", { name: "Manage organization" }));
    expect(await screen.findByRole("menuitemradio", { name: "Planta Norte" })).toHaveAttribute(
      "aria-checked",
      valid ? "true" : "false",
    );

    window.localStorage.clear();
    window.history.replaceState(null, "", "/");
  },
);

test.each([
  ["/company/description", "Description"],
  ["/company/roles", "Roles"],
  ["/company/members", "Members"],
  ["/company/settings", "Settings"],
] as const)(
  "renders /company section directly at %s and responds to popstate",
  async (route, tab) => {
    window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
    window.history.replaceState(null, "", route);
    renderApp(companyAppClient([]));
    expect(await screen.findByRole("heading", { level: 1, name: "Planta Norte" })).toBeVisible();
    expect(screen.getByRole("tab", { name: tab })).toHaveAttribute("aria-selected", "true");
    const nextRoute = route === "/company/members" ? "/company/description" : "/company/members";
    const nextTab = route === "/company/members" ? "Description" : "Members";
    window.history.pushState(null, "", nextRoute);
    act(() => {
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(screen.getByRole("tab", { name: nextTab })).toHaveAttribute("aria-selected", "true");
    window.localStorage.clear();
    window.history.replaceState(null, "", "/");
  },
);

test.each(["/companies/5", "/company/5"])("rejects detail by id at %s", async (route) => {
  window.history.replaceState(null, "", route);
  const urls: string[] = [];
  renderApp(companyAppClient(urls));
  expect(await screen.findByRole("heading", { level: 1, name: "Sessions" })).toBeVisible();
  expect(screen.queryByRole("heading", { level: 1, name: "Planta Norte" })).not.toBeInTheDocument();
  expect(urls.some((u) => u.endsWith("/companies/5"))).toBe(false);
  window.history.replaceState(null, "", "/");
});

test("redirectFor sends authenticated users with accepted terms and a pending invitation back to /companies/invite#<token>", () => {
  const accepted = PLAIN.body as SessionInfo;
  const pendingTerms = PENDING_TERMS_PLAIN.body as SessionInfo;

  writePendingInvitation("tok-pend");
  expect(redirectFor("/login", accepted)).toBe("/companies/invite#tok-pend");
  expect(redirectFor("/register", accepted)).toBe("/companies/invite#tok-pend");
  expect(redirectFor("/password-reset", accepted)).toBe("/companies/invite#tok-pend");
  expect(redirectFor("/terms", accepted)).toBe("/companies/invite#tok-pend");
  expect(redirectFor("/login", pendingTerms)).toBe("/terms");
  clearPendingInvitation();
});

test("resumes pending invitation after signing in and lands on /company/description", async () => {
  const user = userEvent.setup();
  window.localStorage.clear();
  window.sessionStorage.clear();
  let loggedIn = false;
  let companies: Array<{ id: number; name: string; role: string }> = [];

  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => "en",
    fetch: ((url: RequestInfo | URL) => {
      const path = String(url).split("?")[0];
      const ok = (body: unknown, status = 200) =>
        Promise.resolve(new Response(JSON.stringify(body), { status }));
      if (path.endsWith("/auth/session")) {
        return loggedIn ? ok(PLAIN.body) : ok({ code: "unauthenticated", message: "x" }, 401);
      }
      if (path.endsWith("/auth/login")) {
        loggedIn = true;
        return ok(PLAIN.body);
      }
      if (path.endsWith("/companies/invitations/check")) return ok({ valid: true });
      if (path.endsWith("/companies/invitations/accept")) {
        companies = [{ id: 7, name: "Planta Invitada", role: "member" }];
        return ok({
          company_id: 7,
          company_name: "Planta Invitada",
          role: "member",
          already_member: false,
        });
      }
      if (path.endsWith("/companies")) return ok({ companies });
      if (path.endsWith("/companies/7")) {
        return ok({
          id: 7,
          name: "Planta Invitada",
          description: "# Planta\nLista",
          members: [{ name: "Luis", email: "luis@example.com", role: "member" }],
        });
      }
      return ok({});
    }) as typeof fetch,
  });

  window.history.replaceState(null, "", "/companies/invite#tok-flow");
  renderApp(client);

  expect(await screen.findByRole("heading", { level: 1, name: "Sign in" })).toBeVisible();
  expect(readPendingInvitation()).toBe("tok-flow");

  await user.type(screen.getByRole("textbox", { name: "Email" }), "luis@example.com");
  await user.type(screen.getByLabelText(/^Password/), "secreto123");
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByRole("heading", { level: 1, name: "Planta Invitada" })).toBeVisible();
  expect(window.location.pathname).toBe("/company/description");
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("7");
  expect(readPendingInvitation()).toBeNull();

  window.localStorage.clear();
  window.sessionStorage.clear();
  window.history.replaceState(null, "", "/");
});
