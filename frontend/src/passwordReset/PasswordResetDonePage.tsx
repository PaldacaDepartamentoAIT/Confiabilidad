import { useTranslation } from "react-i18next";

import type { LanguageStorage } from "../i18n/language";
import { PublicLayout } from "../layouts/PublicLayout";
import { PublicPage } from "../layouts/PublicPage";
import { navigate } from "../routing/router";

export function PasswordResetDonePage({ storage }: { storage?: LanguageStorage }) {
  const { t } = useTranslation();
  return (
    <PublicLayout storage={storage}>
      <PublicPage title={t("auth.passwordResetDoneTitle")}>
        <p>{t("auth.passwordResetDoneText")}</p>
        <div className="public-actions-row">
          <a
            href="/login"
            className="btn btn-primary"
            onClick={(event) => {
              event.preventDefault();
              navigate("/login");
            }}
          >
            {t("register.signInLink")}
          </a>
        </div>
      </PublicPage>
    </PublicLayout>
  );
}
