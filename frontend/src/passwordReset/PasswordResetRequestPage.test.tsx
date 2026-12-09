import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import { createClient } from "../api/client";
import { LiveAnnouncer } from "../components/LiveAnnouncer";
import { ToastProvider } from "../components/toast/ToastProvider";
import { createI18n } from "../i18n";
import { PasswordResetRequestPage } from "./PasswordResetRequestPage";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });

function renderPage(fetcher: typeof fetch, language = "es") {
  const i18n = createI18n(language);
  const client = createClient({
    kind: "browser",
    appBaseUrl: "",
    language: () => i18n.language,
    fetch: fetcher,
  });
  render(
    <I18nextProvider i18n={i18n}>
      <LiveAnnouncer>
        <ToastProvider>
          <PasswordResetRequestPage client={client} />
        </ToastProvider>
      </LiveAnnouncer>
    </I18nextProvider>,
  );
}

beforeEach(() => {
  window.history.replaceState(null, "", "/password-reset");
  Element.prototype.scrollIntoView = () => {};
});

afterEach(() => {
  vi.useRealTimers();
  delete (Element.prototype as Partial<Element>).scrollIntoView;
  window.history.replaceState(null, "", "/");
});

test("validates email on client and server with focus and rejects invalid formats locally", async () => {
  const user = userEvent.setup();
  const calls: string[] = [];
  let reply: () => Promise<Response> = () =>
    Promise.resolve(
      json(400, { errors: { email: [{ code: "email_domain_without_dot", message: "x" }] } }),
    );
  renderPage((url) => {
    calls.push(String(url));
    return reply();
  });

  const emailInput = screen.getByRole("textbox", { name: "Correo electrónico" });
  fireEvent.blur(emailInput);
  expect(screen.getByText("Completa este campo.")).toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Enviar código" }));
  expect(calls).toEqual([]);
  expect(emailInput).toHaveFocus();

  await user.type(emailInput, "invalido");
  fireEvent.blur(emailInput);
  expect(emailInput).toHaveAccessibleDescription(
    expect.stringContaining("Escribe un correo como nombre@empresa.com.") as string,
  );

  await user.click(screen.getByRole("button", { name: "Enviar código" }));
  expect(calls).toEqual([]);
  expect(emailInput).toHaveFocus();

  await user.clear(emailInput);
  await user.type(emailInput, "ana@localhost");
  await user.click(screen.getByRole("button", { name: "Enviar código" }));

  await vi.waitFor(() =>
    expect(emailInput).toHaveAccessibleDescription(
      expect.stringContaining(
        "El dominio del correo debe tener un punto, como dominio.com.",
      ) as string,
    ),
  );
  expect(emailInput).toHaveFocus();

  reply = () => Promise.reject(new TypeError("network"));
  await user.click(screen.getByRole("button", { name: "Enviar código" }));
  expect(await screen.findByText(/No se pudo conectar/)).toBeInTheDocument();
  expect(emailInput).toHaveValue("ana@localhost");

  reply = () => Promise.resolve(json(500, {}));
  await user.click(screen.getByRole("button", { name: "Enviar código" }));
  expect(
    await screen.findByText("Algo falló en nuestro servidor. Vuelve a intentarlo en unos minutos."),
  ).toBeInTheDocument();
  expect(emailInput).toHaveValue("ana@localhost");
});

test("redirects to verify route on 202 and links back to login", async () => {
  const user = userEvent.setup();
  renderPage(() => Promise.resolve(json(202, { public_id: "pid-99", message: "ok" })));

  const back = screen.getByRole("link", { name: "Volver a iniciar sesión" });
  expect(back).toHaveAttribute("href", "/login");

  await user.type(screen.getByRole("textbox", { name: "Correo electrónico" }), "ana@empresa.com");
  await user.click(screen.getByRole("button", { name: "Enviar código" }));

  await vi.waitFor(() => expect(window.location.pathname).toBe("/password-reset/continue"));
  expect(window.location.hash).toBe("#pid-99");
});

test("shows 429 countdown keeping email and re-enables on zero", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  let first = true;
  renderPage(() => {
    if (first) {
      first = false;
      return Promise.resolve(json(429, { retry_after: 3 }));
    }
    return Promise.resolve(json(202, { public_id: "pid-100", message: "ok" }));
  });

  const emailInput = screen.getByRole("textbox", { name: "Correo electrónico" });
  const submit = screen.getByRole("button", { name: "Enviar código" });
  await user.type(emailInput, "ana@empresa.com");
  await user.click(submit);

  expect(await screen.findByText("Demasiados intentos. Vuelve a intentarlo en 3 s.")).toBeVisible();
  expect(emailInput).toHaveValue("ana@empresa.com");
  expect(submit).toBeDisabled();

  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(submit).toBeEnabled();

  await user.click(submit);
  await vi.waitFor(() => expect(window.location.hash).toBe("#pid-100"));
});

test.each([
  ["es", "Restablecer contraseña", "Enviar código"],
  ["pt-BR", "Redefinir senha", "Enviar código"],
  ["en", "Reset your password", "Send code"],
])("renders request page cleanly in %s and passes axe", async (lang, heading, submitLabel) => {
  renderPage(() => Promise.resolve(json(202, { public_id: "pid-1", message: "ok" })), lang);
  expect(screen.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  expect(screen.getByRole("button", { name: submitLabel })).toBeVisible();
  const results = await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } });
  expect(results.violations).toEqual([]);
});
