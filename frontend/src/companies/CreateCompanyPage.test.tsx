import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import type { ApiClient } from "../api/client";
import { createI18n } from "../i18n";
import { navigate } from "../routing/router";
import { CompaniesProvider } from "./CompaniesProvider";
import { CreateCompanyPage } from "./CreateCompanyPage";

function makeClient(): ApiClient {
  return {
    get: vi.fn().mockResolvedValue({ kind: "ok", status: 200, data: { companies: [] } }),
    post: vi.fn().mockResolvedValue({
      kind: "ok",
      status: 201,
      data: {
        id: 7,
        name: "Planta Norte",
        description: "# Norte",
        members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
      },
    }),
    patch: vi.fn(),
  };
}

function renderCreate(client: ApiClient) {
  const session = {
    user: { email: "ana@example.com", name: "Ana" },
    terms_status: "accepted" as const,
    terms: null,
  };
  return render(
    <I18nextProvider i18n={createI18n("en")}>
      <CompaniesProvider client={client} hasSession>
        <CreateCompanyPage client={client} session={session} />
      </CompaniesProvider>
    </I18nextProvider>,
  );
}

beforeEach(() => {
  window.localStorage.clear();
  window.history.replaceState(null, "", "/companies/new");
});

test("validates name and description on blur and submit", async () => {
  const user = userEvent.setup();
  const client = makeClient();
  renderCreate(client);

  const nameInput = screen.getByLabelText(/organization name/i);
  await user.click(nameInput);
  await user.tab();
  expect(screen.getByText("Enter an organization name.")).toBeInTheDocument();

  await user.clear(nameInput);
  fireEvent.change(nameInput, { target: { value: "A".repeat(101) } });
  const descInput = screen.getByRole("textbox", { name: /description/i });
  descInput.textContent = "B".repeat(5001);
  fireEvent.input(descInput);
  await user.click(screen.getByRole("button", { name: "Create organization" }));
  expect(
    screen.getByText("The organization name cannot be longer than 100 characters."),
  ).toBeInTheDocument();
  expect(
    screen.getByText("The description cannot be longer than 5000 characters."),
  ).toBeInTheDocument();
  expect(client.post).not.toHaveBeenCalled();
});

test("creates company with description, activates it, and navigates to /company", async () => {
  const user = userEvent.setup();
  const client = makeClient();
  renderCreate(client);

  await user.type(screen.getByLabelText(/organization name/i), "  Planta Norte  ");
  const descInput = screen.getByRole("textbox", { name: /description/i });
  descInput.innerHTML = "<h1>Norte</h1>";
  fireEvent.input(descInput);
  await user.click(screen.getByRole("button", { name: "Create organization" }));

  await waitFor(() => expect(window.location.pathname).toBe("/company"));
  expect(client.post).toHaveBeenCalledWith("companies", {
    name: "Planta Norte",
    description: "# Norte",
  });
  expect(window.localStorage.getItem("confiabilidad.activeCompanyId")).toBe("7");
});

test("maps server field errors for name and description", async () => {
  const user = userEvent.setup();
  const client = makeClient();
  client.post = vi.fn().mockResolvedValue({
    kind: "fieldErrors",
    errors: { name: ["name_too_long"], description: ["description_too_long"] },
  });
  renderCreate(client);

  await user.type(screen.getByLabelText(/organization name/i), "Valida");
  await user.click(screen.getByRole("button", { name: "Create organization" }));

  expect(
    await screen.findByText("The organization name cannot be longer than 100 characters."),
  ).toBeInTheDocument();
  expect(
    screen.getByText("The description cannot be longer than 5000 characters."),
  ).toBeInTheDocument();
});

test("confirms with custom dialog before leaving with unsaved changes and skips prompt when empty", async () => {
  const user = userEvent.setup();
  const client = makeClient();
  renderCreate(client);

  // Sin datos no muestra diálogo de confirmación
  act(() => navigate("/profile"));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(window.location.pathname).toBe("/profile");

  // Con datos sin confirmar muestra diálogo personalizado y bloquea si el usuario cancela
  act(() => navigate("/companies/new"));
  await user.type(screen.getByLabelText(/organization name/i), "Planta Oeste");
  act(() => navigate("/profile"));

  expect(screen.getByRole("dialog", { name: "Leave without saving?" })).toBeInTheDocument();
  expect(
    screen.getByText("You have unsaved changes. Are you sure you want to leave?"),
  ).toBeInTheDocument();
  expect(window.location.pathname).toBe("/companies/new");

  await user.click(screen.getByRole("button", { name: "Cancel" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(window.location.pathname).toBe("/companies/new");

  // beforeunload se previene con datos sin confirmar
  const unloadEvent = new Event("beforeunload", { cancelable: true });
  window.dispatchEvent(unloadEvent);
  expect(unloadEvent.defaultPrevented).toBe(true);

  // Si el usuario confirma salida, cierra el diálogo y navega al destino
  act(() => navigate("/profile"));
  expect(screen.getByRole("dialog", { name: "Leave without saving?" })).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Leave" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(window.location.pathname).toBe("/profile");
});

test("clears blocked organization switch on cancel and confirms switch with description-only data", async () => {
  const user = userEvent.setup();
  const makeMultiOrgClient = (): ApiClient => ({
    ...makeClient(),
    get: vi.fn().mockResolvedValue({
      kind: "ok",
      status: 200,
      data: {
        companies: [
          { id: 1, name: "Planta Norte", role: "owner" },
          { id: 2, name: "Planta Sur", role: "member" },
        ],
      },
    }),
  });

  window.localStorage.setItem("confiabilidad.activeCompanyId", "1");
  const first = renderCreate(makeMultiOrgClient());
  await user.type(screen.getByLabelText(/organization name/i), "Planta Nueva");

  await user.click(screen.getByRole("combobox", { name: "Ana" }));
  await user.click(screen.getByRole("menuitem", { name: "Manage organization" }));
  await user.click(await screen.findByRole("menuitemradio", { name: "Planta Sur" }));

  expect(screen.getByRole("dialog", { name: "Leave without saving?" })).toBeInTheDocument();
  expect(window.localStorage.getItem("confiabilidad.activeCompanyId")).toBe("1");

  await user.click(screen.getByRole("button", { name: "Cancel" }));
  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

  await user.click(screen.getByRole("button", { name: "Create organization" }));
  await waitFor(() => expect(window.location.pathname).toBe("/company"));
  expect(window.localStorage.getItem("confiabilidad.activeCompanyId")).toBe("7");
  first.unmount();

  window.localStorage.setItem("confiabilidad.activeCompanyId", "1");
  window.history.replaceState(null, "", "/companies/new");
  renderCreate(makeMultiOrgClient());

  const descInput = screen.getByRole("textbox", { name: /description/i });
  descInput.innerHTML = "<p>Borrador sin guardar</p>";
  fireEvent.input(descInput);

  await user.click(screen.getByRole("combobox", { name: "Ana" }));
  await user.click(screen.getByRole("menuitem", { name: "Manage organization" }));
  await user.click(await screen.findByRole("menuitemradio", { name: "Planta Sur" }));

  expect(screen.getByRole("dialog", { name: "Leave without saving?" })).toBeInTheDocument();
  expect(window.location.pathname).toBe("/companies/new");
  expect(window.localStorage.getItem("confiabilidad.activeCompanyId")).toBe("1");

  await user.click(screen.getByRole("button", { name: "Leave" }));
  await waitFor(() => expect(window.location.pathname).toBe("/company"));
  expect(window.localStorage.getItem("confiabilidad.activeCompanyId")).toBe("2");
});
