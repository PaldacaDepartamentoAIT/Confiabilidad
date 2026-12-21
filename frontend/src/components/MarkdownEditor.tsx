import { useEffect, useMemo, useRef, useState, type ClipboardEvent } from "react";
import { Bold, ChevronDown, Italic, Link2, List } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Menu } from "./menu/Menu";
import {
  htmlToMarkdown,
  isSafeMarkdownUrl,
  looksLikeMarkdown,
  markdownToHtml,
} from "./markdownCodec";
import "./MarkdownEditor.css";

type EditorMode = "rendered" | "markdown";
type HeadingLevel = "1" | "2" | "3" | "4";

export type MarkdownEditorProps = {
  id: string;
  name?: string;
  value: string;
  placeholder?: string;
  invalid?: boolean;
  describedBy?: string;
  ariaLabel?: string;
  onChange: (markdown: string) => void;
  onBlur?: () => void;
};

function wrapTextarea(
  textarea: HTMLTextAreaElement,
  prefix: string,
  suffix: string,
  fallback: string,
): string {
  const start = textarea.selectionStart ?? textarea.value.length;
  const end = textarea.selectionEnd ?? textarea.value.length;
  const selected = textarea.value.slice(start, end) || fallback;
  return (
    textarea.value.slice(0, start) + prefix + selected + suffix + textarea.value.slice(end)
  );
}

function prefixLine(textarea: HTMLTextAreaElement, prefix: string): string {
  const start = textarea.selectionStart ?? textarea.value.length;
  const lineStart = textarea.value.lastIndexOf("\n", Math.max(0, start - 1)) + 1;
  return textarea.value.slice(0, lineStart) + prefix + textarea.value.slice(lineStart);
}

function insertHtmlAtSelection(root: HTMLDivElement, html: string): void {
  root.focus();
  const selection = window.getSelection();
  if (!selection || selection.rangeCount === 0 || !root.contains(selection.anchorNode)) {
    const template = document.createElement("template");
    template.innerHTML = html;
    root.appendChild(template.content);
    return;
  }
  const range = selection.getRangeAt(0);
  range.deleteContents();
  const template = document.createElement("template");
  template.innerHTML = html;
  const fragment = template.content;
  const last = fragment.lastChild;
  range.insertNode(fragment);
  if (last) {
    const nextRange = document.createRange();
    nextRange.setStartAfter(last);
    nextRange.collapse(true);
    selection.removeAllRanges();
    selection.addRange(nextRange);
  }
}

export function MarkdownEditor({
  id,
  name,
  value,
  placeholder,
  invalid,
  describedBy,
  ariaLabel,
  onChange,
  onBlur,
}: MarkdownEditorProps) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<EditorMode>("rendered");
  const editorRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const lastSyncedRef = useRef<string | null>(null);

  useEffect(() => {
    if (mode !== "rendered" || !editorRef.current) return;
    if (lastSyncedRef.current === value) return;
    editorRef.current.innerHTML = value ? markdownToHtml(value) : "";
    lastSyncedRef.current = value;
  }, [mode, value]);

  const headingOptions = useMemo(
    () => [
      { value: "1", label: t("companies.mdHeading1") },
      { value: "2", label: t("companies.mdHeading2") },
      { value: "3", label: t("companies.mdHeading3") },
      { value: "4", label: t("companies.mdHeading4") },
    ],
    [t],
  );

  function syncFromDom() {
    if (!editorRef.current) return;
    const next = htmlToMarkdown(editorRef.current);
    lastSyncedRef.current = next;
    onChange(next);
  }

  function applyHeading(level: HeadingLevel) {
    const hashes = "#".repeat(Number(level));
    if (mode === "markdown" && textareaRef.current) {
      onChange(prefixLine(textareaRef.current, `${hashes} `));
      return;
    }
    if (!editorRef.current) return;
    const text = window.getSelection()?.toString() || t(`companies.mdHeading${level}`);
    insertHtmlAtSelection(
      editorRef.current,
      `<h${level}>${text.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</h${level}>`,
    );
    syncFromDom();
  }

  function applyInline(tag: "strong" | "em", marker: "**" | "*") {
    if (mode === "markdown" && textareaRef.current) {
      const fallback = tag === "strong" ? t("companies.mdBold") : t("companies.mdItalic");
      onChange(wrapTextarea(textareaRef.current, marker, marker, fallback));
      return;
    }
    if (!editorRef.current) return;
    const fallback = tag === "strong" ? t("companies.mdBold") : t("companies.mdItalic");
    const text = window.getSelection()?.toString() || fallback;
    insertHtmlAtSelection(
      editorRef.current,
      `<${tag}>${text.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</${tag}>`,
    );
    syncFromDom();
  }

  function applyList() {
    if (mode === "markdown" && textareaRef.current) {
      onChange(prefixLine(textareaRef.current, "- "));
      return;
    }
    if (!editorRef.current) return;
    const text = window.getSelection()?.toString() || t("companies.mdList");
    insertHtmlAtSelection(
      editorRef.current,
      `<ul><li>${text.replace(/</g, "&lt;").replace(/>/g, "&gt;")}</li></ul>`,
    );
    syncFromDom();
  }

  function applyLink() {
    const rawUrl = window.prompt(t("companies.mdLinkUrlPrompt"));
    if (!rawUrl || !isSafeMarkdownUrl(rawUrl)) return;
    const url = rawUrl.trim();
    if (mode === "markdown" && textareaRef.current) {
      onChange(wrapTextarea(textareaRef.current, "[", `](${url})`, t("companies.mdLinkTextDefault")));
      return;
    }
    if (!editorRef.current) return;
    const label = window.getSelection()?.toString() || t("companies.mdLinkTextDefault");
    const safeLabel = label.replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const safeHref = url.replace(/"/g, "&quot;");
    insertHtmlAtSelection(
      editorRef.current,
      `<a href="${safeHref}" target="_blank" rel="noopener noreferrer">${safeLabel}</a>`,
    );
    syncFromDom();
  }

  function handlePaste(event: ClipboardEvent<HTMLDivElement>) {
    const text = event.clipboardData.getData("text/plain");
    if (!text) return;
    event.preventDefault();
    if (!editorRef.current) return;
    const html = looksLikeMarkdown(text)
      ? markdownToHtml(text)
      : markdownToHtml(text);
    insertHtmlAtSelection(editorRef.current, html);
    syncFromDom();
  }

  function toggleMode() {
    if (mode === "rendered" && editorRef.current) {
      const next = htmlToMarkdown(editorRef.current);
      lastSyncedRef.current = next;
      onChange(next);
      setMode("markdown");
      return;
    }
    lastSyncedRef.current = null;
    setMode("rendered");
  }

  return (
    <div className={invalid ? "md-editor is-invalid" : "md-editor"}>
      <div className="md-toolbar" role="toolbar" aria-label={t("companies.mdToolbarLabel")}>
        <Menu
          label={t("companies.mdHeadingLabel")}
          options={headingOptions}
          onSelect={(val) => applyHeading(val as HeadingLevel)}
          align="left"
          placement="down"
          portal
          renderTrigger={(triggerProps) => (
            <button
              {...triggerProps}
              type="button"
              className="md-tool-btn"
              aria-label={t("companies.mdHeadingLabel")}
            >
              <span>Tt</span>
              <ChevronDown aria-hidden="true" />
            </button>
          )}
        />
        <span className="md-tool-sep" aria-hidden="true" />
        <button
          type="button"
          className="md-tool-btn"
          aria-label={t("companies.mdBold")}
          onClick={() => applyInline("strong", "**")}
        >
          <Bold aria-hidden="true" />
        </button>
        <button
          type="button"
          className="md-tool-btn"
          aria-label={t("companies.mdItalic")}
          onClick={() => applyInline("em", "*")}
        >
          <Italic aria-hidden="true" />
        </button>
        <span className="md-tool-sep" aria-hidden="true" />
        <button
          type="button"
          className="md-tool-btn"
          aria-label={t("companies.mdList")}
          onClick={applyList}
        >
          <List aria-hidden="true" />
        </button>
        <button
          type="button"
          className="md-tool-btn"
          aria-label={t("companies.mdLink")}
          onClick={applyLink}
        >
          <Link2 aria-hidden="true" />
        </button>
        <button
          type="button"
          className="md-tool-btn md-mode-btn"
          aria-label={
            mode === "rendered"
              ? t("companies.mdSwitchToMarkdown")
              : t("companies.mdSwitchToRendered")
          }
          onClick={toggleMode}
        >
          {mode === "rendered" ? "M" : "R"}
        </button>
      </div>

      {mode === "rendered" ? (
        <div
          ref={editorRef}
          id={id}
          role="textbox"
          aria-multiline="true"
          aria-label={ariaLabel}
          aria-invalid={invalid ? true : undefined}
          aria-describedby={describedBy}
          contentEditable
          suppressContentEditableWarning
          className="md-surface"
          data-placeholder={placeholder}
          onInput={syncFromDom}
          onPaste={handlePaste}
          onBlur={onBlur}
        />
      ) : (
        <textarea
          ref={textareaRef}
          id={id}
          name={name}
          className="md-surface md-textarea"
          placeholder={placeholder}
          value={value}
          aria-invalid={invalid ? true : undefined}
          aria-describedby={describedBy}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
        />
      )}
    </div>
  );
}
