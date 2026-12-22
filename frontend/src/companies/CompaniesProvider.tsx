import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { listCompanies, type CompanyDetail, type CompanySummary } from "../api/companies";
import type { ApiClient } from "../api/client";
import {
  readActiveCompanyId,
  readActiveCompanyName,
  writeActiveCompanyId,
  writeActiveCompanyName,
} from "./activeCompanyStorage";

export type CompaniesStatus = "idle" | "loading" | "ready" | "error";

export type CompaniesContextValue = {
  companies: CompanySummary[];
  activeId: number | null;
  activeName: string | null;
  status: CompaniesStatus;
  justCreated: CompanyDetail | null;
  activate: (id: number | null) => void;
  refresh: () => Promise<void>;
  created: (detail: CompanyDetail) => void;
};

const CompaniesContext = createContext<CompaniesContextValue>({
  companies: [],
  activeId: null,
  activeName: null,
  status: "idle",
  justCreated: null,
  activate: () => undefined,
  refresh: async () => undefined,
  created: () => undefined,
});

// eslint-disable-next-line react-refresh/only-export-components
export function useCompanies(): CompaniesContextValue {
  return useContext(CompaniesContext);
}

export function CompaniesProvider({
  client,
  hasSession,
  children,
}: {
  client: ApiClient;
  hasSession: boolean;
  children: ReactNode;
}) {
  const [companies, setCompanies] = useState<CompanySummary[]>([]);
  const [activeId, setActiveId] = useState<number | null>(() => readActiveCompanyId());
  const [cachedName, setCachedName] = useState<string | null>(() => readActiveCompanyName());
  const [status, setStatus] = useState<CompaniesStatus>("idle");
  const [justCreated, setJustCreated] = useState<CompanyDetail | null>(null);

  const load = useCallback(async () => {
    setStatus("loading");
    const result = await listCompanies(client);
    if (result.kind === "ok") {
      const nextCompanies = Array.isArray(result.data?.companies) ? result.data.companies : [];
      setCompanies(nextCompanies);
      setActiveId((current) => {
        const candidate = current ?? readActiveCompanyId();
        const match =
          candidate !== null ? nextCompanies.find((c) => c.id === candidate) : undefined;
        if (match) {
          writeActiveCompanyName(match.name);
          setCachedName(match.name);
          return candidate;
        }
        if (candidate !== null) writeActiveCompanyId(null);
        setCachedName(null);
        return null;
      });
      setStatus("ready");
      return;
    }
    if (result.kind === "unauthenticated" || result.kind === "termsRequired") {
      setCompanies([]);
      setStatus("idle");
      return;
    }
    setStatus("error");
  }, [client]);

  useEffect(() => {
    if (!hasSession) {
      setCompanies([]);
      setJustCreated(null);
      setStatus("idle");
      return;
    }
    void load();
  }, [hasSession, load]);

  const activate = useCallback(
    (id: number | null) => {
      setActiveId((current) => {
        if (current === id) return current;
        writeActiveCompanyId(id);
        if (id === null) {
          writeActiveCompanyName(null);
          setCachedName(null);
        } else {
          const match = companies.find((c) => c.id === id);
          if (match) {
            writeActiveCompanyName(match.name);
            setCachedName(match.name);
          }
        }
        return id;
      });
      setJustCreated((current) => (current && current.id === id ? current : null));
    },
    [companies],
  );

  const created = useCallback((detail: CompanyDetail) => {
    setCompanies((current) => {
      const filtered = current.filter((item) => item.id !== detail.id);
      return [...filtered, { id: detail.id, name: detail.name, role: "owner" as const }].sort(
        (a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "accent" }),
      );
    });
    writeActiveCompanyId(detail.id);
    writeActiveCompanyName(detail.name);
    setActiveId(detail.id);
    setCachedName(detail.name);
    setJustCreated(detail);
    setStatus("ready");
  }, []);

  const activeName =
    activeId === null
      ? null
      : (companies.find((c) => c.id === activeId)?.name ??
        (justCreated?.id === activeId ? justCreated.name : cachedName));

  const value = useMemo(
    () => ({
      companies,
      activeId,
      activeName,
      status,
      justCreated,
      activate,
      refresh: load,
      created,
    }),
    [companies, activeId, activeName, status, justCreated, activate, load, created],
  );

  return <CompaniesContext.Provider value={value}>{children}</CompaniesContext.Provider>;
}
