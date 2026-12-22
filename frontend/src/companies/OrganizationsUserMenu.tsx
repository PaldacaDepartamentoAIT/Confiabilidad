import { Building2, Check, Plus, Eye } from "lucide-react";
import { useTranslation } from "react-i18next";

import type { SidebarUserOption } from "../layouts/Sidebar";
import { navigate } from "../routing/router";
import { useCompanies } from "./CompaniesProvider";

export function useOrganizationsMenuOption(): SidebarUserOption {
  const { t } = useTranslation();
  const { companies, activeId, activate } = useCompanies();
  const list = Array.isArray(companies) ? companies : [];

  const submenu: SidebarUserOption[] =
    list.length === 0
      ? [
          {
            id: "org-empty",
            label: t("companies.noOrganizations"),
            disabled: true,
            onSelect: () => undefined,
          },
        ]
      : list.map((company) => {
          const isActive = company.id === activeId;
          return {
            id: `org-${company.id}`,
            label: (
              <>
                <span>{company.name}</span>
                {isActive ? (
                  <span className="company-meta">({t("companies.activeBadge")})</span>
                ) : null}
              </>
            ),
            icon: isActive ? <Check size={16} aria-hidden="true" /> : undefined,
            selected: isActive,
            onSelect: () => {
              if (company.id !== activeId) activate(company.id);
              navigate("/company");
            },
          };
        });

  if (activeId !== null) {
    submenu.push({
      id: "org-view-active",
      label: t("companies.viewActive"),
      icon: <Eye size={16} aria-hidden="true" />,
      pinned: true,
      onSelect: () => navigate("/company"),
    });
  }

  submenu.push({
    id: "org-create",
    label: t("companies.createOrganization"),
    icon: <Plus size={16} aria-hidden="true" />,
    pinned: true,
    onSelect: () => navigate("/companies/new"),
  });

  return {
    id: "manage-organization",
    label: t("companies.manageOrganization"),
    icon: <Building2 size={16} aria-hidden="true" />,
    onSelect: () => undefined,
    submenu,
  };
}
