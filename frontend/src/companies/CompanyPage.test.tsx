import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import type { ApiClient } from "../api/client";
import { createI18n } from "../i18n";
import {
  ACTIVE_COMPANY_NAME_STORAGE_KEY,
  ACTIVE_COMPANY_STORAGE_KEY,
} from "./activeCompanyStorage";
import { CompaniesProvider } from "./CompaniesProvider";
import { CompanyPage } from "./CompanyPage";

function renderCompany(client: ApiClient) {
  const session = {
    user: { email: "ana@example.com", name: "Ana" },
    terms_status: "accepted" as const,
    terms: null,
  };
  return render(
    <I18nextProvider i18n={createI18n("en")}>
      <CompaniesProvider client={client} hasSession>
        <CompanyPage client={client} session={session} />
      </CompaniesProvider>
    </I18nextProvider>,
  );
}

beforeEach(() => {
  window.localStorage.clear();
  window.history.replaceState(null, "", "/company");
});

test("shows empty state with create action when no active organization", async () => {
  const user = userEvent.setup();
  const client: ApiClient = {
    get: vi.fn().mockResolvedValue({ kind: "ok", status: 200, data: { companies: [] } }),
    post: vi.fn(),
    patch: vi.fn(),
  };
  renderCompany(client);

  expect(await screen.findByText("No active organization")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Create organization" }));
  expect(window.location.pathname).toBe("/companies/new");
});

test("renders Markdown description safely, switches tabs to members, and clears active on 404", async () => {
  const user = userEvent.setup();
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  const client: ApiClient = {
    get: vi.fn().mockImplementation(async (path: string) => {
      if (path === "companies") {
        return {
          kind: "ok",
          status: 200,
          data: { companies: [{ id: 5, name: "Planta Norte", role: "owner" }] },
        };
      }
      return {
        kind: "ok",
        status: 200,
        data: {
          id: 5,
          name: "Planta Norte",
          description:
            "# Resumen\n\nTexto **importante**\n\n- [Sitio](https://planta.example.com)\n- [Portal](http://intranet.example.com)\n- [Correo](mailto:soporte@planta.example.com)\n- [Mal](javascript:alert(1))\n\n<script>alert(1)</script>",
          members: [
            { name: "Ana", email: "ana@example.com", role: "owner" },
            { name: "Luis", email: "luis@example.com", role: "member" },
          ],
        },
      };
    }),
    post: vi.fn(),
    patch: vi.fn(),
  };

  const { unmount } = renderCompany(client);
  const title = await screen.findByRole("heading", { level: 1, name: "Planta Norte" });
  expect(title).toBeInTheDocument();
  expect(window.location.pathname).toBe("/company/description");
  expect(screen.queryByRole("heading", { level: 2, name: "Planta Norte" })).not.toBeInTheDocument();
  expect(title.closest(".company-title-row")).toHaveTextContent("PN");

  expect(screen.getByRole("heading", { level: 1, name: "Resumen" })).toBeInTheDocument();
  expect(screen.getByText("importante").tagName).toBe("STRONG");
  expect(screen.getByRole("link", { name: "Sitio" })).toHaveAttribute(
    "href",
    "https://planta.example.com",
  );
  expect(screen.getByRole("link", { name: "Portal" })).toHaveAttribute(
    "href",
    "http://intranet.example.com",
  );
  expect(screen.getByRole("link", { name: "Correo" })).toHaveAttribute(
    "href",
    "mailto:soporte@planta.example.com",
  );
  expect(screen.queryByRole("link", { name: "Mal" })).not.toBeInTheDocument();
  expect(document.querySelector("script")).toBeNull();

  expect(screen.getAllByRole("tab").map((tab) => tab.textContent)).toEqual([
    "Description",
    "Roles",
    "Members",
    "Settings",
  ]);

  await user.click(screen.getByRole("tab", { name: "Roles" }));
  expect(window.location.pathname).toBe("/company/roles");
  expect(screen.getByRole("tabpanel", { name: "Roles" })).toBeEmptyDOMElement();

  await user.click(screen.getByRole("tab", { name: "Settings" }));
  expect(window.location.pathname).toBe("/company/settings");
  expect(screen.getByRole("tabpanel", { name: "Settings" })).toBeEmptyDOMElement();

  await user.click(screen.getByRole("tab", { name: "Members" }));
  expect(window.location.pathname).toBe("/company/members");
  expect(screen.getByRole("button", { name: "Invite members" })).toBeVisible();
  const table = screen.getByRole("table");
  expect(table).toBeVisible();
  expect(within(table).getByText("Ana")).toBeVisible();
  expect(within(table).getByText("ana@example.com")).toBeVisible();
  expect(within(table).getByText("Owner")).toBeVisible();
  expect(within(table).getByText("Luis")).toBeVisible();
  expect(within(table).getByText("luis@example.com")).toBeVisible();
  expect(within(table).getByText("Member")).toBeVisible();

  await user.click(screen.getAllByRole("combobox", { name: "Actions" })[0]);
  const actionsMenu = screen.getByRole("listbox", { name: "Actions" });
  expect(table.contains(actionsMenu)).toBe(false);
  expect(screen.getByRole("option", { name: "View role" })).toBeVisible();
  expect(screen.getByRole("option", { name: "Remove" })).toBeVisible();

  await user.click(screen.getByRole("checkbox", { name: "Select Ana" }));
  expect(screen.getByText("1 member selected")).toBeVisible();
  const actionButtons = screen.getAllByRole("combobox", { name: "Actions" });
  expect(actionButtons.length).toBeGreaterThanOrEqual(2);
  await user.click(actionButtons[actionButtons.length - 1]);
  expect(screen.getByRole("option", { name: "Remove" })).toBeVisible();

  const search = screen.getByLabelText("Search members");
  await user.type(search, "Luis");
  expect(within(table).getByText("Luis")).toBeVisible();
  expect(within(table).queryByText("Ana")).not.toBeInTheDocument();
  await user.clear(search);
  await user.type(search, "nadie");
  expect(screen.getByText("No members match your search.")).toBeVisible();
  unmount();

  const client404: ApiClient = {
    get: vi.fn().mockImplementation(async (path: string) =>
      path === "companies"
        ? {
            kind: "ok",
            status: 200,
            data: { companies: [{ id: 5, name: "Planta Norte", role: "owner" }] },
          }
        : { kind: "notFound" },
    ),
    post: vi.fn(),
    patch: vi.fn(),
  };
  renderCompany(client404);
  await waitFor(() => expect(screen.getByText("No active organization")).toBeInTheDocument());
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBeNull();
  expect(window.localStorage.getItem(ACTIVE_COMPANY_NAME_STORAGE_KEY)).toBeNull();
});

const TWO_COMPANIES: Record<string, unknown> = {
  companies: {
    companies: [
      { id: 5, name: "Planta Norte", role: "owner" },
      { id: 6, name: "Planta Sur", role: "member" },
    ],
  },
  "companies/5": {
    id: 5,
    name: "Planta Norte",
    description: "# Norte",
    members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
  },
  "companies/6": {
    id: 6,
    name: "Planta Sur",
    description: "# Sur",
    members: [{ name: "Luis", email: "luis@example.com", role: "member" }],
  },
};

const makeTwoCompaniesClient = (): ApiClient => ({
  get: vi
    .fn()
    .mockImplementation(async (p: string) => ({ kind: "ok", status: 200, data: TWO_COMPANIES[p] })),
  post: vi.fn(),
  patch: vi.fn(),
});

test.each([
  ["/company/description", "Description"],
  ["/company/roles", "Roles"],
  ["/company/members", "Members"],
  ["/company/settings", "Settings"],
] as const)("renders initial section directly at %s", async (route, tabName) => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  window.history.replaceState(null, "", route);
  renderCompany(makeTwoCompaniesClient());
  await screen.findByRole("heading", { level: 1, name: "Planta Norte" });
  expect(screen.getByRole("tab", { name: tabName })).toHaveAttribute("aria-selected", "true");
  expect(screen.getByRole("tabpanel", { name: tabName })).toBeVisible();
});

test("updates active section on browser back/forward (popstate)", async () => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  window.history.replaceState(null, "", "/company/description");
  renderCompany(makeTwoCompaniesClient());
  await screen.findByRole("heading", { level: 1, name: "Norte" });
  for (const [route, tabName] of [
    ["/company/members", "Members"],
    ["/company/roles", "Roles"],
    ["/company/settings", "Settings"],
    ["/company/description", "Description"],
  ] as const) {
    window.history.pushState(null, "", route);
    act(() => {
      window.dispatchEvent(new PopStateEvent("popstate"));
    });
    expect(screen.getByRole("tab", { name: tabName })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel", { name: tabName })).toBeVisible();
  }
});

test("updates the single /company view when switching active organization", async () => {
  const user = userEvent.setup();
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  window.history.replaceState(null, "", "/company/description");
  renderCompany(makeTwoCompaniesClient());
  expect(await screen.findByRole("heading", { level: 1, name: "Norte" })).toBeVisible();
  await user.click(screen.getByRole("combobox", { name: "Ana" }));
  await user.click(screen.getByRole("menuitem", { name: "Manage organization" }));
  await user.click(await screen.findByRole("menuitemradio", { name: "Planta Sur" }));
  expect(await screen.findByRole("heading", { level: 1, name: "Planta Sur" })).toBeVisible();
  expect(await screen.findByRole("heading", { level: 1, name: "Sur" })).toBeVisible();
  expect(window.location.pathname).toBe("/company/description");
});

test("renders GFM tables, horizontal rules, ordered lists, and strikethrough in company description", async () => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  const client: ApiClient = {
    get: vi.fn().mockImplementation(async (path: string) => {
      if (path === "companies") {
        return {
          kind: "ok",
          status: 200,
          data: { companies: [{ id: 5, name: "Planta Norte", role: "owner" }] },
        };
      }
      return {
        kind: "ok",
        status: 200,
        data: {
          id: 5,
          name: "Planta Norte",
          description: [
            "---",
            "",
            "### 3. Funcionalidades Principales",
            "",
            "| Módulo | Descripción |",
            "| :-- | --: |",
            "| **Panel de Monitoreo** | Seguimiento ~~manual~~ automático |",
            "",
            "1. Paso uno",
            "2. Paso dos",
          ].join("\n"),
          members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
        },
      };
    }),
    post: vi.fn(),
    patch: vi.fn(),
  };

  renderCompany(client);
  await screen.findByRole("heading", { level: 3, name: "3. Funcionalidades Principales" });
  const descPanel = screen.getByRole("tabpanel", { name: "Description" });
  expect(descPanel.querySelector("hr")).toBeInTheDocument();
  const table = descPanel.querySelector("table")!;
  expect(table).toBeInTheDocument();
  expect(table.querySelectorAll("th").length).toBe(2);
  expect(table.querySelector("td strong")).toHaveTextContent("Panel de Monitoreo");
  expect(table.querySelector("td del")).toHaveTextContent("manual");
  expect(descPanel.querySelectorAll("ol > li")).toHaveLength(2);
});

test("renders empty description state when description is empty", async () => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "5");
  const client: ApiClient = {
    get: vi.fn().mockImplementation(async (path: string) =>
      path === "companies"
        ? {
            kind: "ok",
            status: 200,
            data: { companies: [{ id: 5, name: "Planta Norte", role: "owner" }] },
          }
        : {
            kind: "ok",
            status: 200,
            data: {
              id: 5,
              name: "Planta Norte",
              description: "",
              members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
            },
          },
    ),
    post: vi.fn(),
    patch: vi.fn(),
  };

  renderCompany(client);
  expect(await screen.findByText("No description provided.")).toBeVisible();
});
