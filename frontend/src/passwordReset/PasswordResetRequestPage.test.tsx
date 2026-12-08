import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

function renderPage(fetcher: typeof fetch) {
  const i18n = createI18n("es");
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

  await user.type(emailInput, "invalido");
  await user.click(screen.getByRole("button", { name: "Enviar código" }));
  expect(calls).toEqual([]);
  expect(emailInput).toHaveFocus();
  expect(emailInput).toHaveAccessibleDescription(
    expect.stringContaining("Escribe un correo como nombre@empresa.com.") as string,
  );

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
