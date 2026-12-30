import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import type { ApiClient } from "../api/client";
import { createI18n } from "../i18n";
import { ACTIVE_COMPANY_STORAGE_KEY } from "./activeCompanyStorage";
import { CompaniesProvider } from "./CompaniesProvider";
import { CompanyMembersTab } from "./CompanyMembersTab";
import { CompanyPage } from "./CompanyPage";

function makeClient(overrides: Partial<ApiClient> = {}): ApiClient {
  return {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    ...overrides,
  };
}

function renderTab(props: Partial<Parameters<typeof CompanyMembersTab>[0]> = {}) {
  const client = props.client ?? makeClient();
  return {
    client,
    ...render(
      <I18nextProvider i18n={createI18n("en")}>
        <main>
          <CompanyMembersTab
            members={[
              { name: "Ana", email: "ana@example.com", role: "owner" },
              { name: "Luis", email: "luis@example.com", role: "member" },
            ]}
            companyId={5}
            isOwner
            client={client}
            onUnauthenticated={vi.fn()}
            onTermsRequired={vi.fn()}
            {...props}
          />
        </main>
      </I18nextProvider>,
    ),
  };
}

test("hides Invite members button when user is not the owner", () => {
  renderTab({ isOwner: false });
  expect(screen.queryByRole("button", { name: "Invite members" })).not.toBeInTheDocument();
});

test("opens accessible invite modal, validates client email, and closes on cancel/Escape", async () => {
  const user = userEvent.setup();
  const { client } = renderTab();

  await user.click(screen.getByRole("button", { name: "Invite members" }));
  const dialog = screen.getByRole("dialog", { name: "Invite member" });
  expect(dialog).toHaveAttribute("open");
  expect(
    await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } }),
  ).toMatchObject({
    violations: [],
  });

  await user.click(within(dialog).getByRole("button", { name: "Send invitation" }));
  expect(within(dialog).getByText("Fill in this field.")).toBeInTheDocument();

  await user.type(within(dialog).getByLabelText(/Email/), "not-an-email");
  await user.click(within(dialog).getByRole("button", { name: "Send invitation" }));
  expect(within(dialog).getByText("Enter an email like name@company.com.")).toBeInTheDocument();
  expect(client.post).not.toHaveBeenCalled();

  await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();

  await user.click(screen.getByRole("button", { name: "Invite members" }));
  fireEvent(screen.getByRole("dialog"), new Event("cancel", { cancelable: true }));
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

test("shows already_member error under field and closes with confirmation on success", async () => {
  const user = userEvent.setup();
  const post = vi
    .fn()
    .mockResolvedValueOnce({ kind: "fieldErrors", errors: { email: ["already_member"] } })
    .mockResolvedValueOnce({
      kind: "ok",
      status: 201,
      data: { message: "The invitation has been sent." },
    });
  renderTab({ client: makeClient({ post }) });

  await user.click(screen.getByRole("button", { name: "Invite members" }));
  const dialog = screen.getByRole("dialog");
  const input = within(dialog).getByLabelText(/Email/);
  await user.type(input, "luis@example.com");
  await user.click(within(dialog).getByRole("button", { name: "Send invitation" }));

  expect(
    await within(dialog).findByText("This person is already a member of the organization."),
  ).toBeInTheDocument();
  expect(screen.getByRole("dialog")).toBeInTheDocument();

  await user.clear(input);
  await user.type(input, "nuevo@example.com");
  await user.click(within(dialog).getByRole("button", { name: "Send invitation" }));

  await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  expect(post).toHaveBeenLastCalledWith("companies/5/invitations", { email: "nuevo@example.com" });
  expect(screen.getByText("The invitation has been sent.")).toBeInTheDocument();
});

test("shows rate-limit countdown in modal", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    const post = vi.fn().mockResolvedValue({ kind: "rateLimited", retryAfter: 30 });
    renderTab({ client: makeClient({ post }) });

    await user.click(screen.getByRole("button", { name: "Invite members" }));
    const dialog = screen.getByRole("dialog");
    await user.type(within(dialog).getByLabelText(/Email/), "nuevo@example.com");
    await user.click(within(dialog).getByRole("button", { name: "Send invitation" }));

    expect(await within(dialog).findByText(/30/)).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Send invitation" })).toBeDisabled();
    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    expect(within(dialog).getByRole("button", { name: "Send invitation" })).toBeEnabled();
  } finally {
    vi.useRealTimers();
  }
});

test("CompanyPage hides Invite members when active organization role is not owner", async () => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "9");
  window.history.replaceState(null, "", "/company/members");
  const pageClient = makeClient({
    get: vi.fn().mockImplementation(async (path: string) =>
      path === "companies"
        ? {
            kind: "ok",
            status: 200,
            data: { companies: [{ id: 9, name: "Planta B", role: "member" }] },
          }
        : {
            kind: "ok",
            status: 200,
            data: {
              id: 9,
              name: "Planta B",
              description: "",
              members: [{ name: "Luis", email: "luis@example.com", role: "member" }],
            },
          },
    ),
  });
  render(
    <I18nextProvider i18n={createI18n("en")}>
      <CompaniesProvider client={pageClient} hasSession>
        <CompanyPage
          client={pageClient}
          session={{
            user: { email: "luis@example.com", name: "Luis" },
            terms_status: "accepted",
            terms: null,
          }}
        />
      </CompaniesProvider>
    </I18nextProvider>,
  );
  expect(await screen.findByText("luis@example.com")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Invite members" })).not.toBeInTheDocument();
});
