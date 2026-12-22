import { act, renderHook, waitFor } from "@testing-library/react";
import type { ReactNode } from "react";

import type { ApiClient } from "../api/client";
import {
  ACTIVE_COMPANY_NAME_STORAGE_KEY,
  ACTIVE_COMPANY_STORAGE_KEY,
} from "./activeCompanyStorage";
import { CompaniesProvider, useCompanies } from "./CompaniesProvider";

function makeClient(companies: Array<{ id: number; name: string; role: "owner" }>): ApiClient {
  return {
    get: vi.fn().mockResolvedValue({ kind: "ok", status: 200, data: { companies } }),
    post: vi.fn(),
    patch: vi.fn(),
  };
}

function wrapper(client: ApiClient, hasSession: boolean) {
  return ({ children }: { children: ReactNode }) => (
    <CompaniesProvider client={client} hasSession={hasSession}>
      {children}
    </CompaniesProvider>
  );
}

beforeEach(() => {
  window.localStorage.clear();
});

test("loads companies, restores valid active id, and discards unknown id", async () => {
  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "2");
  const client = makeClient([
    { id: 1, name: "Alfa", role: "owner" },
    { id: 2, name: "Beta", role: "owner" },
  ]);

  const { result } = renderHook(() => useCompanies(), { wrapper: wrapper(client, true) });
  await waitFor(() => expect(result.current.status).toBe("ready"));
  expect(result.current.activeId).toBe(2);

  window.localStorage.setItem(ACTIVE_COMPANY_STORAGE_KEY, "999");
  const { result: other } = renderHook(() => useCompanies(), { wrapper: wrapper(client, true) });
  await waitFor(() => expect(other.current.status).toBe("ready"));
  expect(other.current.activeId).toBeNull();
  expect(window.localStorage.getItem(ACTIVE_COMPANY_STORAGE_KEY)).toBeNull();
});

test("activate only writes when changed and created inserts and activates", async () => {
  const spy = vi.spyOn(Storage.prototype, "setItem");
  const client = makeClient([{ id: 1, name: "Alfa", role: "owner" }]);
  const { result } = renderHook(() => useCompanies(), { wrapper: wrapper(client, true) });
  await waitFor(() => expect(result.current.status).toBe("ready"));

  act(() => result.current.activate(1));
  act(() => result.current.activate(1));
  expect(spy.mock.calls.filter(([key]) => key === ACTIVE_COMPANY_STORAGE_KEY)).toHaveLength(1);
  expect(spy.mock.calls.filter(([key]) => key === ACTIVE_COMPANY_NAME_STORAGE_KEY)).toHaveLength(1);
  expect(result.current.activeName).toBe("Alfa");

  act(() =>
    result.current.created({
      id: 3,
      name: "Boreal",
      description: "# Boreal",
      members: [{ name: "Ana", email: "ana@example.com", role: "owner" }],
    }),
  );
  expect(result.current.activeId).toBe(3);
  expect(result.current.companies.map((c) => c.name)).toEqual(["Alfa", "Boreal"]);
  expect(result.current.justCreated?.id).toBe(3);
  spy.mockRestore();
});
