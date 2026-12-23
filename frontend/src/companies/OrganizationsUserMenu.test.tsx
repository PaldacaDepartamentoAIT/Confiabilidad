import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import type { ApiClient } from "../api/client";
import { privateSidebarUser } from "../auth/privateNav";
import { createI18n } from "../i18n";
import { Sidebar } from "../layouts/Sidebar";
import { ACTIVE_COMPANY_STORAGE_KEY } from "./activeCompanyStorage";
import { CompaniesProvider } from "./CompaniesProvider";
import { useOrganizationsMenuOption } from "./OrganizationsUserMenu";
import { useTranslation } from "react-i18next";

function Harness() {
  const { t } = useTranslation();
  const orgOption = useOrganizationsMenuOption();
  const user = privateSidebarUser({ name: "Ana Pérez", email: "ana@example.com" }, t, vi.fn(), [
    orgOption,
  ]);
  return <Sidebar items={[]} user={user} />;
}

function renderWithClient(client: ApiClient) {
  return render(
    <I18nextProvider i18n={createI18n("en")}>
      <CompaniesProvider client={client} hasSession>
        <Harness />
      </CompaniesProvider>
    </I18nextProvider>,
  );
}

beforeEach(() => {
  window.localStorage.clear();
  window.history.replaceState(null, "", "/profile");
});

test("shows empty state and hides View active organization when user has no organizations", async () => {
  const user = userEvent.setup();
  const client: ApiClient = {
    get: vi.fn().mockResolvedValue({ kind: "ok", status: 200, data: { companies: [] } }),
    post: vi.fn(),
    patch: vi.fn(),
  };
  const { container } = renderWithClient(client);

  await user.click(screen.getByRole("combobox", { name: "Ana Pérez" }));
  const manage = screen.getByRole("menuitem", { name: "Manage organization" });
  expect(manage).toHaveAttribute("aria-haspopup", "menu");
  await user.click(manage);

  expect(screen.getByRole("menuitem", { name: "No organizations yet" })).toHaveAttribute(
    "aria-disabled",
    "true",
  );
  expect(
    screen.queryByRole("menuitem", { name: "View active organization" }),
  ).not.toBeInTheDocument();
  expect(screen.getByRole("menuitem", { name: "Create organization" })).toBeVisible();
  expect(
    (await axe.run(container, { rules: { "color-contrast": { enabled: false } } })).violations,
  ).toEqual([]);

  await user.click(screen.getByRole("menuitem", { name: "Create organization" }));
  expect(window.location.pathname).toBe("/companies/new");
});

test("lists organizations with active highlighted, switches active, and opens active detail", async () => {
  const user = userEvent.setup();
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "1");
  const client: ApiClient = {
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
    post: vi.fn(),
    patch: vi.fn(),
  };
  renderWithClient(client);

  const openSubmenu = async () => {
    await user.click(screen.getByRole("combobox", { name: "Ana Pérez" }));
    await user.click(await screen.findByRole("menuitem", { name: "Manage organization" }));
  };

  await openSubmenu();
  expect(await screen.findByRole("menuitemradio", { name: "Planta Norte" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  expect(screen.getByRole("menuitemradio", { name: "Planta Sur" })).toHaveAttribute(
    "aria-checked",
    "false",
  );
  expect(screen.getByRole("menuitem", { name: "View active organization" })).toBeVisible();
  expect(screen.getByRole("menuitem", { name: "Create organization" })).toBeVisible();

  await user.click(screen.getByRole("menuitem", { name: "View active organization" }));
  expect(window.location.pathname).toBe("/company");
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("1");

  window.history.replaceState(null, "", "/profile");
  const setItemSpy = vi.spyOn(Storage.prototype, "setItem");
  await openSubmenu();
  await user.click(screen.getByRole("menuitemradio", { name: "Planta Norte" }));
  expect(window.location.pathname).toBe("/company");
  expect(setItemSpy.mock.calls.filter(([key]) => key === ACTIVE_COMPANY_STORAGE_KEY)).toHaveLength(
    0,
  );
  setItemSpy.mockRestore();

  window.history.replaceState(null, "", "/profile");
  await openSubmenu();
  await user.click(screen.getByRole("menuitem", { name: "Create organization" }));
  expect(window.location.pathname).toBe("/companies/new");
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("1");

  await openSubmenu();
  await user.click(screen.getByRole("menuitemradio", { name: "Planta Sur" }));
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("2");
  expect(window.location.pathname).toBe("/company");
});
