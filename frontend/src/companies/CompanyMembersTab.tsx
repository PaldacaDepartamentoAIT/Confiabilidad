import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";

import type { CompanyMember, CompanyRole } from "../api/companies";
import { Button } from "../components/Button";
import { IconButton } from "../components/IconButton";
import { Table, type TableColumn, type TableRow } from "../components/data/Table";
import "../components/fields/field.css";
import { Menu } from "../components/menu/Menu";
import { IconEye, IconMoreVertical, IconTrash } from "../icons";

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
  const [selectedIds, setSelectedIds] = useState<Set<string>>(() => new Set());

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
    { key: "actions", header: t("companies.colActions") },
  ];

  const rows: TableRow[] = filtered.map((member) => ({
    id: member.email,
    cells: {
      name: member.name,
      email: member.email,
      role: t(ROLE_KEY[member.role]),
      actions: (
        <div className="company-member-menu">
          <Menu
            label={t("companies.colActions")}
            align="right"
            selectable={false}
            portal
            options={[
              { value: "view-role", label: t("companies.viewRole"), icon: <IconEye /> },
              { value: "remove", label: t("companies.removeMember"), icon: <IconTrash /> },
            ]}
            onSelect={() => undefined}
            renderTrigger={(triggerProps) => (
              <IconButton
                {...triggerProps}
                size="sm"
                label={t("companies.colActions")}
                icon={<IconMoreVertical />}
              />
            )}
          />
        </div>
      ),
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
        <Button type="button" variant="primary" onClick={() => undefined}>
          {t("companies.inviteMembers")}
        </Button>
      </div>
      <Table
        label={t("companies.membersTitle")}
        columns={columns}
        rows={rows}
        emptyMessage={t("companies.membersEmpty")}
        selection={{
          selectedIds,
          onChange: setSelectedIds,
          selectAllLabel: t("companies.selectAllMembers"),
          rowLabel: (row) => t("companies.selectMember", { name: String(row.cells.name ?? row.id) }),
          selectedLabel: (count) =>
            count === 1 ? t("companies.selectedOne") : t("companies.selectedMany", { count }),
          actions: (
            <Menu
              label={t("companies.colActions")}
              align="right"
              placement="up"
              selectable={false}
              portal
              options={[{ value: "remove", label: t("companies.removeMember"), icon: <IconTrash /> }]}
              onSelect={() => undefined}
              renderTrigger={(triggerProps) => (
                <IconButton
                  {...triggerProps}
                  size="sm"
                  label={t("companies.colActions")}
                  icon={<IconMoreVertical />}
                />
              )}
            />
          ),
        }}
      />
    </div>
  );
}
