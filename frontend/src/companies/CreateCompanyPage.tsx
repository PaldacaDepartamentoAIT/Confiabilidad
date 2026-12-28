import { useId, useState, type FormEvent } from "react";
import type { ParseKeys } from "i18next";
import { useTranslation } from "react-i18next";

import { createCompany } from "../api/companies";
import { Block } from "../components/Block";
import { Button } from "../components/Button";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormMessage } from "../components/FormMessage";
import { MarkdownEditor } from "../components/MarkdownEditor";
import { TextField } from "../components/fields/TextField";
import "../components/fields/field.css";
import { IconAlert } from "../icons";
import { navigate } from "../routing/router";
import { useCompanies } from "./CompaniesProvider";
import { CompanyShell, useSessionActions, type CompanyPageProps } from "./CompanyShell";
import { useUnsavedChangesGuard } from "./useUnsavedChangesGuard";
import "./CompanyPages.css";

const NAME_MAX = 100;
const DESCRIPTION_MAX = 5000;

function validateName(raw: string): "companies.nameRequired" | "companies.nameTooLong" | null {
  const trimmed = raw.trim();
  if (!trimmed) return "companies.nameRequired";
  if (trimmed.length > NAME_MAX) return "companies.nameTooLong";
  return null;
}

function validateDescription(raw: string): "companies.descriptionTooLong" | null {
  return raw.trim().length > DESCRIPTION_MAX ? "companies.descriptionTooLong" : null;
}

export function CreateCompanyPage(props: CompanyPageProps) {
  const { t } = useTranslation();
  const { created } = useCompanies();
  const { goLogin, goTerms } = useSessionActions(props);
  const descId = useId();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [nameError, setNameError] = useState<string | undefined>(undefined);
  const [descError, setDescError] = useState<string | undefined>(undefined);
  const [formError, setFormError] = useState<ParseKeys | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const hasUnsaved = name.trim().length > 0 || description.trim().length > 0;
  const leaveGuard = useUnsavedChangesGuard(hasUnsaved);

  function checkName(value: string): boolean {
    const key = validateName(value);
    setNameError(key ? t(key) : undefined);
    return key === null;
  }

  function checkDescription(value: string): boolean {
    const key = validateDescription(value);
    setDescError(key ? t(key) : undefined);
    return key === null;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setFormError(null);
    const nameOk = checkName(name);
    const descOk = checkDescription(description);
    if (!nameOk || !descOk || submitting) return;

    setSubmitting(true);
    const result = await createCompany(props.client, {
      name: name.trim(),
      description: description.trim(),
    });
    setSubmitting(false);

    if (result.kind === "ok") {
      leaveGuard.allowNextNavigation();
      created(result.data);
      navigate("/company");
      return;
    }
    if (result.kind === "unauthenticated") return goLogin();
    if (result.kind === "termsRequired") return goTerms(result.termsStatus);
    if (result.kind === "fieldErrors") {
      let mapped = false;
      const nameCode = result.errors.name?.[0];
      if (nameCode === "name_too_long") {
        setNameError(t("companies.nameTooLong"));
        mapped = true;
      } else if (nameCode === "required" || nameCode === "blank" || nameCode === "null") {
        setNameError(t("companies.nameRequired"));
        mapped = true;
      }
      if (result.errors.description?.[0] === "description_too_long") {
        setDescError(t("companies.descriptionTooLong"));
        mapped = true;
      }
      if (!mapped) setFormError("companies.createError");
      return;
    }
    setFormError("companies.createError");
  }

  return (
    <CompanyShell {...props} title={t("companies.createTitle")}>
      <Block title={t("companies.createSectionTitle")}>
        <form className="company-form" onSubmit={(e) => void handleSubmit(e)} noValidate>
          <TextField
            label={t("companies.nameLabel")}
            name="name"
            required
            value={name}
            error={nameError}
            onChange={(e) => {
              setName(e.target.value);
              if (nameError) checkName(e.target.value);
            }}
            onBlur={() => checkName(name)}
          />
          <div className="fld">
            <label htmlFor={descId} data-ui="field-label">
              {t("companies.descriptionLabel")}
            </label>
            <MarkdownEditor
              id={descId}
              name="description"
              ariaLabel={t("companies.descriptionLabel")}
              placeholder={t("companies.descriptionPlaceholder")}
              value={description}
              invalid={Boolean(descError)}
              describedBy={descError ? `${descId}-error` : undefined}
              onChange={(next) => {
                setDescription(next);
                if (descError) checkDescription(next);
              }}
              onBlur={() => checkDescription(description)}
            />
            {descError ? (
              <p className="error-msg" id={`${descId}-error`}>
                <IconAlert />
                <span>{descError}</span>
              </p>
            ) : null}
          </div>
          {formError ? <FormMessage type="error" messageKey={formError} /> : null}
          <div className="company-actions">
            <Button type="submit" variant="primary" disabled={submitting}>
              {t("companies.createSubmit")}
            </Button>
          </div>
        </form>
      </Block>
      <ConfirmDialog
        open={leaveGuard.open}
        title={t("companies.unsavedLeaveTitle")}
        message={t("companies.unsavedLeaveConfirm")}
        confirmLabel={t("companies.unsavedLeaveAction")}
        cancelLabel={t("companies.cancel")}
        onConfirm={leaveGuard.confirmLeave}
        onCancel={leaveGuard.cancelLeave}
      />
    </CompanyShell>
  );
}
