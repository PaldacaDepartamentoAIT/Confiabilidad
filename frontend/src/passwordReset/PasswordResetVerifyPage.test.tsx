import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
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

function renderPage(responses: (() => Promise<Response>)[], hasCookie = true, language = "es") {
  const urls: string[] = [];
  if (hasCookie) document.cookie = "csrftoken=token";
  const fetcher = (url: RequestInfo | URL) => {
    urls.push(String(url));
    const next = responses.shift();
    return next ? next() : Promise.reject(new Error(`unexpected ${String(url)}`));
  };
  const i18n = createI18n(language);
  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => i18n.language,
    fetch: fetcher as typeof fetch,
  });
  const tokens = createTokenStorage(null);
  tokens.set("tok-prev");
  const onSessionCleared = vi.fn();
  const view = render(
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
  return { urls, tokens, onSessionCleared, unmount: view.unmount };
}

beforeEach(() => {
  window.history.replaceState(null, "", "/password-reset/continue#pid-1");
  Element.prototype.scrollIntoView = () => {};
});

afterEach(() => {
  vi.useRealTimers();
  delete (Element.prototype as Partial<Element>).scrollIntoView;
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

  expect(
    await screen.findByText(
      "Si tu correo corresponde a una cuenta activa, recibirás un código de 6 dígitos. Revisa también la carpeta de spam.",
    ),
  ).toBeVisible();
  expect(screen.getByText(/El código caduca en 15:00\./)).toBeInTheDocument();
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

test("allows immediate first resend, enforces 60s cooldown and blocks at 0 left", async () => {
  const user = userEvent.setup();
  const { unmount } = renderPage([
    reply(200, STATUS),
    reply(202, { result: "resent" }),
    reply(200, { ...STATUS, resend_in: 60, resends_left: 4 }),
  ]);

  const resendBtn = await screen.findByRole("button", { name: "Enviar otro código" });
  expect(resendBtn).toBeEnabled();
  await user.click(resendBtn);

  expect(
    await screen.findByText(
      "Si tu correo corresponde a una cuenta activa, recibirás un código nuevo en unos minutos.",
    ),
  ).toBeVisible();
  expect(await screen.findByRole("button", { name: "Enviar otro código en 60 s" })).toBeDisabled();
  unmount();

  renderPage([reply(200, { ...STATUS, resends_left: 0 })]);
  expect(
    await screen.findByText("No puedes pedir más códigos. Vuelve a solicitar el restablecimiento."),
  ).toBeVisible();
  expect(screen.getByRole("button", { name: "Enviar otro código" })).toBeDisabled();
  expect(
    screen.getByRole("link", { name: "Volver a solicitar el restablecimiento" }),
  ).toHaveAttribute("href", "/password-reset");
});

test("locks verify on 5th failed attempt keeping resend active and handles reload/policy error", async () => {
  const user = userEvent.setup();
  const { unmount } = renderPage([
    reply(200, STATUS),
    reply(400, { code: "wrong_code", message: "x" }),
    reply(200, { ...STATUS, locked: true }),
  ]);

  await user.type(await screen.findByLabelText(/^Código de verificación/), "111111");
  await user.click(screen.getByRole("button", { name: "Verificar" }));

  expect(
    await screen.findByText(
      "Has agotado los intentos con este código. Pide uno nuevo para continuar.",
    ),
  ).toBeVisible();
  expect(screen.getByRole("button", { name: "Verificar" })).toBeDisabled();
  expect(screen.getByRole("button", { name: "Enviar otro código" })).toBeEnabled();
  unmount();

  const reloaded = renderPage([
    reply(200, { ...STATUS, code_expires_in: 540 }),
    reply(200, { result: "verified" }),
    reply(400, { errors: { password: [{ code: "password_too_common", message: "x" }] } }),
    reply(200, { result: "password_reset" }),
    reply(200, { result: "logged_out" }),
  ]);
  expect(await screen.findByText(/El código caduca en 9:00\./)).toBeInTheDocument();
  await user.type(screen.getByLabelText(/^Código de verificación/), "654321");
  await user.click(screen.getByRole("button", { name: "Verificar" }));

  const pwd = await screen.findByLabelText(/^Nueva contraseña/);
  await user.type(pwd, "turbina-compresor-7");
  await user.click(screen.getByRole("button", { name: "Restablecer contraseña" }));

  await vi.waitFor(() =>
    expect(pwd).toHaveAccessibleDescription(
      expect.stringContaining("Esta contraseña es demasiado común.") as string,
    ),
  );
  await user.click(screen.getByRole("button", { name: "Restablecer contraseña" }));
  await vi.waitFor(() => expect(window.location.pathname).toBe("/password-reset/done"));
  reloaded.unmount();
});

test("handles code expiry timer, full request expiry and 429 countdowns", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  renderPage([
    reply(200, { ...STATUS, code_expires_in: 2 }),
    reply(429, { retry_after: 3 }),
    reply(400, { code: "expired", message: "x" }),
    reply(400, { code: "expired", message: "x" }),
    reply(200, { result: "verified" }),
    reply(429, { retry_after: 2 }),
    reply(400, { code: "expired", message: "x" }),
    reply(200, { ...STATUS, expired: true }),
  ]);

  await screen.findByText(/El código caduca en 0:02\./);
  await act(() => vi.advanceTimersByTimeAsync(2000));
  expect(screen.getByText("El código ha caducado. Pide uno nuevo.")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Enviar otro código" }));
  expect(await screen.findByText("Demasiados intentos. Vuelve a intentarlo en 3 s.")).toBeVisible();
  await act(() => vi.advanceTimersByTimeAsync(3000));

  await user.type(screen.getByLabelText(/^Código de verificación/), "654321");
  await user.click(screen.getByRole("button", { name: "Verificar" }));
  expect(
    await screen.findByText("La solicitud de restablecimiento ha caducado. Vuelve a solicitarla."),
  ).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Volver a solicitar el restablecimiento" }),
  ).toHaveAttribute("href", "/password-reset");

  await user.click(screen.getByRole("button", { name: "Enviar otro código" }));
  await vi.waitFor(() =>
    expect(
      screen.getAllByRole("link", { name: "Volver a solicitar el restablecimiento" }),
    ).toHaveLength(2),
  );

  await user.click(screen.getByRole("button", { name: "Verificar" }));
  await user.type(await screen.findByLabelText(/^Nueva contraseña/), "turbina-compresor-7");
  await user.click(screen.getByRole("button", { name: "Restablecer contraseña" }));
  expect(await screen.findByText("Demasiados intentos. Vuelve a intentarlo en 2 s.")).toBeVisible();

  await act(() => vi.advanceTimersByTimeAsync(2000));
  await user.click(screen.getByRole("button", { name: "Restablecer contraseña" }));
  expect(await screen.findByLabelText(/^Código de verificación/)).toBeVisible();
  expect(
    screen.getByRole("link", { name: "Volver a solicitar el restablecimiento" }),
  ).toHaveAttribute("href", "/password-reset");
});

test.each([
  ["es", "Escribe el código de verificación"],
  ["pt-BR", "Digite o código de verificação"],
  ["en", "Enter the verification code"],
])("renders verify page in %s with no axe violations", async (lang, heading) => {
  renderPage([reply(200, STATUS)], true, lang);
  expect(await screen.findByRole("heading", { level: 1, name: heading })).toBeVisible();
  expect(
    await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } }),
  ).toMatchObject({ violations: [] });
});
