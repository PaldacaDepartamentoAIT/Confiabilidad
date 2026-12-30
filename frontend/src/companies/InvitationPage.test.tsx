import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import type { SessionInfo } from "../api/auth";
import type { ApiClient } from "../api/client";
import { createI18n } from "../i18n";
import { ACTIVE_COMPANY_STORAGE_KEY } from "./activeCompanyStorage";
import { CompaniesProvider } from "./CompaniesProvider";
import { InvitationPage } from "./InvitationPage";
import { readPendingInvitation } from "./pendingInvitationStorage";

const SESSION: SessionInfo = {
  user: { email: "ana@example.com", name: "Ana" },
  terms_status: "accepted",
  terms: null,
};

function makeClient(overrides: Partial<ApiClient> = {}): ApiClient {
  return {
    get: vi.fn().mockResolvedValue({
      kind: "ok",
      status: 200,
      data: { companies: [{ id: 7, name: "Planta Invitada", role: "member" }] },
    }),
    post: vi.fn(),
    patch: vi.fn(),
    ...overrides,
  };
}

function renderInvite(
  hash: string,
  client: ApiClient,
  session: SessionInfo | null | undefined,
  extra: Partial<Parameters<typeof InvitationPage>[0]> = {},
) {
  window.history.replaceState(null, "", hash ? `/companies/invite#${hash}` : "/companies/invite");
  return render(
    <I18nextProvider i18n={createI18n("en")}>
      <CompaniesProvider
        client={client}
        hasSession={Boolean(session && session.terms_status === "accepted")}
      >
        <InvitationPage client={client} session={session} {...extra} />
      </CompaniesProvider>
    </I18nextProvider>,
  );
}

beforeEach(() => {
  window.localStorage.clear();
  window.sessionStorage.clear();
});

test("shows invalid notice immediately when hash is missing or check/accept returns notFound", async () => {
  const client = makeClient({ post: vi.fn().mockResolvedValue({ kind: "notFound" }) });
  const first = renderInvite("", client, null);
  expect(screen.getByRole("heading", { name: "Invalid invitation" })).toBeInTheDocument();
  expect(
    await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } }),
  ).toMatchObject({
    violations: [],
  });
  first.unmount();

  renderInvite("bad-token", client, null);
  expect(await screen.findByRole("heading", { name: "Invalid invitation" })).toBeInTheDocument();
  expect(client.post).toHaveBeenCalledWith("companies/invitations/check", { token: "bad-token" });
  expect(readPendingInvitation()).toBeNull();
});

test("accepts invitation when authenticated with matching email, activates org, and goes to /company/description", async () => {
  const post = vi.fn().mockResolvedValue({
    kind: "ok",
    status: 200,
    data: { company_id: 7, company_name: "Planta Invitada", role: "member", already_member: false },
  });
  const client = makeClient({ post });
  renderInvite("tok-ok", client, SESSION);

  await waitFor(() => expect(window.location.pathname).toBe("/company/description"));
  expect(post).toHaveBeenCalledWith("companies/invitations/accept", { token: "tok-ok" });
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBe("7");
  expect(readPendingInvitation()).toBeNull();
});

test("shows mismatch notice and preserves pending token when signing out to switch account", async () => {
  const user = userEvent.setup();
  const post = vi.fn().mockImplementation(async (path: string) => {
    if (path === "companies/invitations/accept") {
      return { kind: "refused", code: "invitation_email_mismatch" };
    }
    return { kind: "ok", status: 200, data: {} };
  });
  const onLoggedOut = vi.fn();
  renderInvite("tok-mismatch", makeClient({ post }), SESSION, { onLoggedOut });

  expect(
    await screen.findByRole("heading", { name: "Signed in with another account" }),
  ).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "Sign out" }));

  await waitFor(() => expect(window.location.pathname).toBe("/login"));
  expect(post).toHaveBeenCalledWith("auth/logout", {});
  expect(onLoggedOut).toHaveBeenCalledTimes(1);
  expect(readPendingInvitation()).toBe("tok-mismatch");
});

test("stores pending token and redirects to /login when unauthenticated with valid token, or /terms when terms pending", async () => {
  const post = vi.fn().mockResolvedValue({ kind: "ok", status: 200, data: { valid: true } });
  const unauthClient = makeClient({
    get: vi.fn().mockResolvedValue({ kind: "unauthenticated" }),
    post,
  });
  const first = renderInvite("tok-anon", unauthClient, undefined);

  await waitFor(() => expect(window.location.pathname).toBe("/login"));
  expect(readPendingInvitation()).toBe("tok-anon");
  first.unmount();

  window.sessionStorage.clear();
  const onTermsRequired = vi.fn();
  renderInvite(
    "tok-terms",
    makeClient(),
    { ...SESSION, terms_status: "not_accepted" },
    { onTermsRequired },
  );
  await waitFor(() => expect(window.location.pathname).toBe("/terms"));
  expect(onTermsRequired).toHaveBeenCalledWith("not_accepted");
  expect(readPendingInvitation()).toBe("tok-terms");
});
