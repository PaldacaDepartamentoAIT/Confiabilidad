import { act, render, screen, waitFor } from "@testing-library/react";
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
            "# Resumen\n\nTexto **importante**\n\n- [Sitio](https://planta.example.com)\n- [Mal](javascript:alert(1))\n\n<script>alert(1)</script>",
          members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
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
  const table = screen.getByRole("table");
  expect(table).toBeVisible();
  expect(screen.getAllByRole("columnheader").map((th) => th.textContent)).toEqual([
    "Name",
    "Email",
    "Role",
  ]);
  expect(screen.getByRole("cell", { name: "Ana" })).toBeVisible();
  expect(screen.getByRole("cell", { name: "ana@example.com" })).toBeVisible();
  expect(screen.getByRole("cell", { name: "Owner" })).toBeVisible();
  expect(screen.queryByRole("button", { name: "Invite members" })).not.toBeInTheDocument();
  expect(screen.queryByRole("combobox", { name: "Actions" })).not.toBeInTheDocument();
  expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();

  const search = screen.getByLabelText("Search members");
  await user.type(search, "owner");
  expect(screen.getByRole("cell", { name: "Ana" })).toBeVisible();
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
