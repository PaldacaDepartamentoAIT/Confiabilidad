import { useTranslation } from "react-i18next";

import type { ApiClient } from "../api/client";
import { completeRegistration } from "../api/registration";
import { NewPasswordForm } from "../flows/NewPasswordForm";

type PasswordStepProps = {
  client: ApiClient;
  publicId: string;
  code: string;
  onCreated: () => void;
  // Un rechazo del código lo resuelve quien guarda el código (RF-011); aquí no se reintenta.
  onCodeRejected: (code: string) => void;
};

export function PasswordStep({
  client,
  publicId,
  code,
  onCreated,
  onCodeRejected,
}: PasswordStepProps) {
  const { t } = useTranslation();

  return (
    <NewPasswordForm
      publicId={publicId}
      code={code}
      submitPassword={(id, verifiedCode, password) =>
        completeRegistration(client, id, verifiedCode, password)
      }
      title={t("register.passwordTitle")}
      passwordLabel={t("register.passwordLabel")}
      submitLabel={t("register.passwordSubmit")}
      onCompleted={onCreated}
      onCodeRejected={onCodeRejected}
    />
  );
}
