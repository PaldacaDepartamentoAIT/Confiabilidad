import { useEffect, useMemo, useRef, useState, type ClipboardEvent } from "react";
import { Bold, ChevronDown, Italic, Link2, List } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Menu } from "./menu/Menu";
import { htmlToMarkdown, isSafeMarkdownUrl, markdownToHtml } from "./markdownCodec";
import "./MarkdownEditor.css";

type EditorMode = "rendered" | "markdown";
type TextStyle = "p" | "1" | "2" | "3" | "4";
type ToolKey = "heading" | "bold" | "italic" | "link";
type TextareaSelection = { start: number; end: number };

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

function escapeText(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttr(text: string): string {
  return escapeText(text).replace(/"/g, "&quot;");
}

function insertHtmlAtRange(
  root: HTMLDivElement,
  range: Range | null,
  html: string,
  placeCaretInside?: string,
): void {
  root.focus();
  const template = document.createElement("template");
  template.innerHTML = html;
  const fragment = template.content;
  const firstEl = fragment.firstElementChild;
  const last = fragment.lastChild;

  if (range && root.contains(range.commonAncestorContainer)) {
    range.deleteContents();
    range.insertNode(fragment);
  } else {
    root.appendChild(fragment);
  }

  const selection = window.getSelection();
  if (!selection) return;
  const nextRange = document.createRange();
  const caretTarget =
    placeCaretInside && firstEl ? (firstEl.querySelector(placeCaretInside) ?? firstEl) : null;
  if (caretTarget) {
    nextRange.setStart(caretTarget, 0);
    nextRange.collapse(true);
  } else if (last) {
    nextRange.setStartAfter(last);
    nextRange.collapse(true);
  } else {
    return;
  }
  selection.removeAllRanges();
  selection.addRange(nextRange);
}

function replaceTextareaSelection(
  current: string,
  sel: TextareaSelection,
  transform: (selected: string) => string,
): string {
  const selected = current.slice(sel.start, sel.end);
  return current.slice(0, sel.start) + transform(selected) + current.slice(sel.end);
}

function prefixCurrentLine(textarea: HTMLTextAreaElement, prefix: string): string {
  const start = textarea.selectionStart ?? textarea.value.length;
  const lineStart = textarea.value.lastIndexOf("\n", Math.max(0, start - 1)) + 1;
  return textarea.value.slice(0, lineStart) + prefix + textarea.value.slice(lineStart);
}

function replaceHeadingLines(current: string, sel: TextareaSelection, style: TextStyle): string {
  const lineStart = current.lastIndexOf("\n", Math.max(0, sel.start - 1)) + 1;
  const endAnchor = Math.max(sel.start, sel.end - 1);
  const nextNewline = current.indexOf("\n", endAnchor);
  const lineEnd = nextNewline === -1 ? current.length : nextNewline;
  const block = current.slice(lineStart, lineEnd);
  const transformed = block
    .split("\n")
    .map((line) => {
      const stripped = line.replace(/^#+\s*/, "");
      if (style === "p") return stripped;
      return stripped ? `${"#".repeat(Number(style))} ${stripped}` : "";
    })
    .join("\n");
  return current.slice(0, lineStart) + transformed + current.slice(lineEnd);
}

function findEnclosingBlock(root: HTMLDivElement, node: Node): HTMLElement | null {
  let current: Node | null = node;
  while (current && current !== root) {
    if (current.nodeType === Node.ELEMENT_NODE) {
      const tag = (current as HTMLElement).tagName.toLowerCase();
      if (tag === "h1" || tag === "h2" || tag === "h3" || tag === "h4" || tag === "p") {
        return current as HTMLElement;
      }
    }
    current = current.parentNode;
  }
  return null;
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
  const [hintTool, setHintTool] = useState<ToolKey | null>(null);
  const [linkOpen, setLinkOpen] = useState(false);
  const [linkUrl, setLinkUrl] = useState("");
  const [linkError, setLinkError] = useState<string | null>(null);
  const editorRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const linkInputRef = useRef<HTMLInputElement>(null);
  const linkWrapRef = useRef<HTMLDivElement>(null);
  const lastSyncedRef = useRef<string | null>(null);
  const savedRangeRef = useRef<Range | null>(null);
  const savedTaSelRef = useRef<TextareaSelection | null>(null);
  const hintTimerRef = useRef<number | null>(null);

  useEffect(() => {
    if (mode !== "rendered" || !editorRef.current) return;
    if (lastSyncedRef.current === value) return;
    editorRef.current.innerHTML = value ? markdownToHtml(value) : "";
    lastSyncedRef.current = value;
  }, [mode, value]);

  useEffect(() => {
    if (linkOpen) linkInputRef.current?.focus();
  }, [linkOpen]);

  useEffect(() => {
    if (!linkOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (linkWrapRef.current && !linkWrapRef.current.contains(event.target as Node)) {
        setLinkOpen(false);
      }
    };
    document.addEventListener("mousedown", onPointerDown);
    return () => document.removeEventListener("mousedown", onPointerDown);
  }, [linkOpen]);

  useEffect(() => {
    return () => {
      if (hintTimerRef.current !== null) window.clearTimeout(hintTimerRef.current);
    };
  }, []);

  const headingOptions = useMemo(
    () => [
      { value: "p", label: t("companies.mdNormalText") },
      { value: "1", label: t("companies.mdHeading1") },
      { value: "2", label: t("companies.mdHeading2") },
      { value: "3", label: t("companies.mdHeading3") },
      { value: "4", label: t("companies.mdHeading4") },
    ],
    [t],
  );

  function showSelectHint(tool: ToolKey) {
    if (hintTimerRef.current !== null) window.clearTimeout(hintTimerRef.current);
    setHintTool(tool);
    hintTimerRef.current = window.setTimeout(() => setHintTool(null), 2500);
  }

  function clearHint() {
    if (hintTimerRef.current !== null) {
      window.clearTimeout(hintTimerRef.current);
      hintTimerRef.current = null;
    }
    setHintTool(null);
  }

  function getSelectedText(): { text: string; range: Range | null; taSel: TextareaSelection | null } {
    if (mode === "markdown" && textareaRef.current) {
      const ta = textareaRef.current;
      const start = ta.selectionStart ?? 0;
      const end = ta.selectionEnd ?? 0;
      return { text: ta.value.slice(start, end), range: null, taSel: { start, end } };
    }
    const sel = window.getSelection();
    if (sel && sel.rangeCount > 0 && editorRef.current?.contains(sel.anchorNode)) {
      const range = sel.getRangeAt(0).cloneRange();
      return { text: sel.toString(), range, taSel: null };
    }
    return { text: "", range: null, taSel: null };
  }

  function syncFromDom() {
    if (!editorRef.current) return;
    const next = htmlToMarkdown(editorRef.current);
    lastSyncedRef.current = next;
    onChange(next);
  }

  function applyTextStyle(style: TextStyle) {
    clearHint();
    if (mode === "markdown") {
      const sel = savedTaSelRef.current;
      if (!sel || sel.end <= sel.start) return showSelectHint("heading");
      onChange(replaceHeadingLines(value, sel, style));
      savedTaSelRef.current = null;
      return;
    }
    const range = savedRangeRef.current;
    if (!range || range.collapsed || !editorRef.current) return showSelectHint("heading");
    const tag = style === "p" ? "p" : `h${style}`;
    const startBlock = findEnclosingBlock(editorRef.current, range.startContainer);
    const endBlock = findEnclosingBlock(editorRef.current, range.endContainer);
    if (startBlock && startBlock === endBlock) {
      const cleanText = (startBlock.textContent ?? "").replace(/^#+\s*/, "");
      const replacement = document.createElement(tag);
      replacement.textContent = cleanText;
      startBlock.replaceWith(replacement);
    } else {
      const cleanText = range.toString().replace(/^#+\s*/gm, "");
      insertHtmlAtRange(editorRef.current, range, `<${tag}>${escapeText(cleanText)}</${tag}>`);
    }
    savedRangeRef.current = null;
    syncFromDom();
  }

  function applyInline(tool: "bold" | "italic", tag: "strong" | "em", marker: "**" | "*") {
    setLinkOpen(false);
    const { text, range, taSel } = getSelectedText();
    if (!text) return showSelectHint(tool);
    clearHint();
    if (mode === "markdown" && taSel) {
      onChange(replaceTextareaSelection(value, taSel, (selected) => `${marker}${selected}${marker}`));
      return;
    }
    if (!editorRef.current || !range) return;
    insertHtmlAtRange(editorRef.current, range, `<${tag}>${escapeText(text)}</${tag}>`);
    syncFromDom();
  }

  function applyList() {
    clearHint();
    setLinkOpen(false);
    if (mode === "markdown" && textareaRef.current) {
      onChange(prefixCurrentLine(textareaRef.current, "- "));
      return;
    }
    if (!editorRef.current) return;
    const { text, range } = getSelectedText();
    const inner = text ? escapeText(text) : "<br>";
    insertHtmlAtRange(editorRef.current, range, `<ul><li>${inner}</li></ul>`, text ? undefined : "li");
    syncFromDom();
  }

  function handleLinkButtonClick() {
    if (linkOpen) {
      setLinkOpen(false);
      return;
    }
    const { text, range, taSel } = getSelectedText();
    if (!text) return showSelectHint("link");
    clearHint();
    savedRangeRef.current = range;
    savedTaSelRef.current = taSel;
    setLinkUrl("");
    setLinkError(null);
    setLinkOpen(true);
  }

  function confirmLink() {
    if (!isSafeMarkdownUrl(linkUrl)) {
      setLinkError(t("companies.mdLinkInvalidUrl"));
      return;
    }
    const url = linkUrl.trim();
    if (mode === "markdown") {
      const sel = savedTaSelRef.current;
      if (sel && sel.end > sel.start) {
        onChange(replaceTextareaSelection(value, sel, (label) => `[${label}](${url})`));
      }
      savedTaSelRef.current = null;
    } else if (editorRef.current && savedRangeRef.current) {
      const label = savedRangeRef.current.toString();
      insertHtmlAtRange(
        editorRef.current,
        savedRangeRef.current,
        `<a href="${escapeAttr(url)}" target="_blank" rel="noopener noreferrer">${escapeText(label)}</a>`,
      );
      savedRangeRef.current = null;
      syncFromDom();
    }
    setLinkOpen(false);
    setLinkUrl("");
    setLinkError(null);
  }

  function handlePaste(event: ClipboardEvent<HTMLDivElement>) {
    const text = event.clipboardData.getData("text/plain");
    if (!text) return;
    event.preventDefault();
    if (!editorRef.current) return;
    const { range } = getSelectedText();
    insertHtmlAtRange(editorRef.current, range, markdownToHtml(text));
    syncFromDom();
  }

  function toggleMode() {
    clearHint();
    setLinkOpen(false);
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

  function renderHint(tool: ToolKey) {
    if (hintTool !== tool) return null;
    return (
      <span className="md-hint-bubble" role="status">
        {t("companies.mdSelectTextFirst")}
      </span>
    );
  }

  return (
    <div className={invalid ? "md-editor is-invalid" : "md-editor"}>
      <div className="md-toolbar" role="toolbar" aria-label={t("companies.mdToolbarLabel")}>
        <div className="md-tool-wrap">
          {renderHint("heading")}
          <Menu
            label={t("companies.mdHeadingLabel")}
            options={headingOptions}
            onSelect={(val) => applyTextStyle(val as TextStyle)}
            align="left"
            placement="down"
            portal
            renderTrigger={(triggerProps) => (
              <button
                {...triggerProps}
                type="button"
                className="md-tool-btn"
                aria-label={t("companies.mdHeadingLabel")}
                onMouseDown={(e) => e.preventDefault()}
                onClick={(e) => {
                  setLinkOpen(false);
                  const { text, range, taSel } = getSelectedText();
                  if (!text) {
                    e.preventDefault();
                    showSelectHint("heading");
                    return;
                  }
                  clearHint();
                  savedRangeRef.current = range;
                  savedTaSelRef.current = taSel;
                  triggerProps.onClick();
                }}
              >
                <span>Tt</span>
                <ChevronDown aria-hidden="true" />
              </button>
            )}
          />
        </div>
        <span className="md-tool-sep" aria-hidden="true" />
        <div className="md-tool-wrap">
          {renderHint("bold")}
          <button
            type="button"
            className="md-tool-btn"
            aria-label={t("companies.mdBold")}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => applyInline("bold", "strong", "**")}
          >
            <Bold aria-hidden="true" />
          </button>
        </div>
        <div className="md-tool-wrap">
          {renderHint("italic")}
          <button
            type="button"
            className="md-tool-btn"
            aria-label={t("companies.mdItalic")}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => applyInline("italic", "em", "*")}
          >
            <Italic aria-hidden="true" />
          </button>
        </div>
        <span className="md-tool-sep" aria-hidden="true" />
        <div className="md-tool-wrap">
          <button
            type="button"
            className="md-tool-btn"
            aria-label={t("companies.mdList")}
            onMouseDown={(e) => e.preventDefault()}
            onClick={applyList}
          >
            <List aria-hidden="true" />
          </button>
        </div>
        <div className="md-tool-wrap" ref={linkWrapRef}>
          {renderHint("link")}
          {linkOpen ? (
            <div className="md-link-popover" role="dialog" aria-label={t("companies.mdLinkFieldLabel")}>
              <label className="md-link-label" htmlFor={`${id}-link-url`}>
                {t("companies.mdLinkFieldLabel")} <span className="md-link-req">*</span>
              </label>
              <div className="md-link-row">
                <input
                  ref={linkInputRef}
                  id={`${id}-link-url`}
                  type="url"
                  className="md-link-input"
                  placeholder={t("companies.mdLinkPlaceholder")}
                  value={linkUrl}
                  onChange={(e) => {
                    setLinkUrl(e.target.value);
                    if (linkError) setLinkError(null);
                  }}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      confirmLink();
                    } else if (e.key === "Escape") {
                      e.preventDefault();
                      setLinkOpen(false);
                    }
                  }}
                />
                <button type="button" className="md-link-confirm" onClick={confirmLink}>
                  {t("companies.mdLinkConfirm")}
                </button>
              </div>
              {linkError ? <p className="md-link-error">{linkError}</p> : null}
            </div>
          ) : null}
          <button
            type="button"
            className="md-tool-btn"
            aria-label={t("companies.mdLink")}
            onMouseDown={(e) => e.preventDefault()}
            onClick={handleLinkButtonClick}
          >
            <Link2 aria-hidden="true" />
          </button>
        </div>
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
