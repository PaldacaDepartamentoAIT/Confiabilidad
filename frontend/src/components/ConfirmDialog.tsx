import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { useTranslation } from "react-i18next";

import { IconX } from "../icons";
import { Button } from "./Button";
import "./ConfirmDialog.css";

const EXIT_DURATION_MS = 200;

export type ConfirmDialogProps = {
  open: boolean;
  title: string;
  message: string;
  confirmLabel: string;
  cancelLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
};

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  cancelLabel,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const { t } = useTranslation();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const messageId = useId();
  const [mounted, setMounted] = useState(open);
  const [leaving, setLeaving] = useState(false);

  useEffect(() => {
    if (open) {
      setMounted(true);
      setLeaving(false);
      return;
    }
    if (!mounted) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) {
      setMounted(false);
      setLeaving(false);
      return;
    }
    setLeaving(true);
    const timer = window.setTimeout(() => {
      setMounted(false);
      setLeaving(false);
    }, EXIT_DURATION_MS);
    return () => window.clearTimeout(timer);
  }, [open, mounted]);

  useEffect(() => {
    if (!mounted) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (dialogRef.current && !dialogRef.current.open) dialogRef.current.showModal();
    return () => {
      if (opener?.isConnected) opener.focus();
    };
  }, [mounted]);

  if (!mounted) return null;

  return createPortal(
    <dialog
      ref={dialogRef}
      className={leaving ? "confirm-modal is-leaving" : "confirm-modal"}
      aria-labelledby={titleId}
      aria-describedby={messageId}
      onCancel={(event) => {
        event.preventDefault();
        if (!leaving) onCancel();
      }}
      onClick={(event) => {
        if (!leaving && event.target === event.currentTarget) onCancel();
      }}
    >
      <div className="confirm-box">
        <div className="confirm-head">
          <h2 id={titleId} className="confirm-title">
            {title}
          </h2>
          <button
            type="button"
            className="confirm-close"
            aria-label={t("button.close")}
            onClick={() => {
              if (!leaving) onCancel();
            }}
          >
            <IconX />
          </button>
        </div>
        <p id={messageId} className="confirm-message">
          {message}
        </p>
        <div className="confirm-actions">
          <Button type="button" variant="secondary" onClick={onCancel} disabled={leaving}>
            {cancelLabel}
          </Button>
          <Button type="button" variant="primary" onClick={onConfirm} disabled={leaving}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </dialog>,
    document.body,
  );
}
