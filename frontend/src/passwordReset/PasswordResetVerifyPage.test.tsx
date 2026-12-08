import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import { createClient } from "../api/client";
import { createTokenStorage } from "../auth/tokenStorage";
import { LiveAnnouncer } from "../components/LiveAnnouncer";
import { ToastProvider } from "../components/toast/ToastProvider";
import { createI18n } from "../i18n";
import { PasswordResetVerifyPage } from "./PasswordResetVerifyPage";

const STATUS = {
  code_expires_in: 900,
  resend_in: 0,
  resends_left: 5,
  locked: false,
  expired: false,
};
const reply = (status: number, body: unknown) => () =>
  Promise.resolve(new Response(JSON.stringify(body), { status }));

function renderPage(responses: (() => Promise<Response>)[], hasCookie = true) {
  const urls: string[] = [];
  if (hasCookie) document.cookie = "csrftoken=token";
  const fetcher = (url: RequestInfo | URL) => {
    urls.push(String(url));
    const next = responses.shift();
    return next ? next() : Promise.reject(new Error(`unexpected ${String(url)}`));
  };
  const i18n = createI18n("es");
  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => i18n.language,
    fetch: fetcher as typeof fetch,
  });
  const tokens = createTokenStorage(null);
  tokens.set("tok-prev");
  const onSessionCleared = vi.fn();
  render(
    <I18nextProvider i18n={i18n}>
      <LiveAnnouncer>
        <ToastProvider>
          <PasswordResetVerifyPage
            client={client}
            tokenStorage={tokens}
            onSessionCleared={onSessionCleared}
          />
        </ToastProvider>
      </LiveAnnouncer>
    </I18nextProvider>,
  );
  return { urls, tokens, onSessionCleared };
}

beforeEach(() => window.history.replaceState(null, "", "/password-reset/continue#pid-1"));

afterEach(() => {
  window.history.replaceState(null, "", "/");
  document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
  window.localStorage.clear();
  window.sessionStorage.clear();
});

test("hides any email, verifies code in memory and closes sessions on complete", async () => {
  const user = userEvent.setup();
  const { urls, tokens, onSessionCleared } = renderPage(
    [
      reply(401, { code: "unauthenticated", message: "x" }),
      reply(200, STATUS),
      reply(200, { result: "verified" }),
      reply(200, { result: "password_reset" }),
      reply(200, { result: "logged_out" }),
    ],
    false,
  );

  expect(await screen.findByText(/El código caduca en 15:00\./)).toBeInTheDocument();
  expect(document.body.textContent).not.toMatch(/@/);

  await user.type(screen.getByLabelText(/^Código de verificación/), "654321");
  await user.click(screen.getByRole("button", { name: "Verificar" }));

  const pwd = await screen.findByLabelText(/^Nueva contraseña/);
  expect(document.body.textContent).not.toMatch(/@/);
  expect(window.localStorage.length).toBe(0);
  expect(window.sessionStorage.length).toBe(0);

  await user.type(pwd, "turbina-compresor-7");
  await user.click(screen.getByRole("button", { name: "Restablecer contraseña" }));

  await vi.waitFor(() => expect(window.location.pathname).toBe("/password-reset/done"));
  expect(urls).toEqual([
    "/api/browser/v1/auth/session?language=es",
    "/api/browser/v1/password-reset/status",
    "/api/browser/v1/password-reset/verify",
    "/api/browser/v1/password-reset/complete",
    "/api/browser/v1/auth/logout",
  ]);
  expect(tokens.get()).toBeNull();
  expect(onSessionCleared).toHaveBeenCalledTimes(1);
});

test("shows invalid link page when status returns not found", async () => {
  renderPage([reply(404, { code: "not_found", message: "x" })]);
  expect(await screen.findByRole("heading", { name: "Enlace no válido" })).toBeVisible();
  expect(screen.getByText("El enlace no es válido o ha caducado.")).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Volver a solicitar el restablecimiento" }),
  ).toHaveAttribute("href", "/password-reset");
});
