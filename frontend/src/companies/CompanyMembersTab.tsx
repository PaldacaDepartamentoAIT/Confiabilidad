import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import type { CompanyMember, CompanyRole } from "../api/companies";
import { Table, type TableColumn, type TableRow } from "../components/data/Table";
import "../components/fields/field.css";

const ROLE_KEY: Record<
  CompanyRole,
  "companies.roleOwner" | "companies.roleAdmin" | "companies.roleMember"
> = {
  owner: "companies.roleOwner",
  admin: "companies.roleAdmin",
  member: "companies.roleMember",
};

export function CompanyMembersTab({ members }: { members: CompanyMember[] }) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return members;
    return members.filter((m) => {
      const roleText = t(ROLE_KEY[m.role]).toLowerCase();
      return (
        m.name.toLowerCase().includes(q) ||
        m.email.toLowerCase().includes(q) ||
        roleText.includes(q)
      );
    });
  }, [members, query, t]);

  const columns: TableColumn[] = [
    { key: "name", header: t("companies.colName") },
    { key: "email", header: t("companies.colEmail"), kind: "code" },
    { key: "role", header: t("companies.colRole") },
  ];

  const rows: TableRow[] = filtered.map((member) => ({
    id: member.email,
    cells: {
      name: member.name,
      email: member.email,
      role: t(ROLE_KEY[member.role]),
    },
  }));

  return (
    <div className="company-members">
      <div className="company-members-bar">
        <div className="company-search">
          <input
            type="search"
            className="field"
            aria-label={t("companies.searchMembers")}
            placeholder={t("companies.searchMembersPlaceholder")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
      </div>
      <Table
        label={t("companies.membersTitle")}
        columns={columns}
        rows={rows}
        emptyMessage={t("companies.membersEmpty")}
      />
    </div>
  );
}
