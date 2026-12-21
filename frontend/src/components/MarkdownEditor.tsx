import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ClipboardEvent,
  type KeyboardEvent,
} from "react";
import { Bold, ChevronDown, Italic, Link2, List } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Menu } from "./menu/Menu";
import { htmlToMarkdown, isSafeMarkdownUrl, markdownToHtml } from "./markdownCodec";
import "./MarkdownEditor.css";

type EditorMode = "rendered" | "markdown";
type TextStyle = "p" | "1" | "2" | "3" | "4";
type ToolKey = "bold" | "italic" | "link";
type TextareaSelection = { start: number; end: number };
type ActiveFormat = { style: TextStyle; bold: boolean; italic: boolean };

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

const DEFAULT_FORMAT: ActiveFormat = { style: "p", bold: false, italic: false };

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

function replaceHeadingLines(
  current: string,
  sel: TextareaSelection,
  style: TextStyle,
): { next: string; caret: number } {
  const lineStart = current.lastIndexOf("\n", Math.max(0, sel.start - 1)) + 1;
  const endAnchor = sel.end > sel.start ? sel.end - 1 : sel.start;
  const nextNewline = current.indexOf("\n", endAnchor);
  const lineEnd = nextNewline === -1 ? current.length : nextNewline;
  const block = current.slice(lineStart, lineEnd);
  const prefix = style === "p" ? "" : `${"#".repeat(Number(style))} `;
  const transformed = block
    .split("\n")
    .map((line) => {
      const stripped = line.replace(/^#+\s*/, "");
      return `${prefix}${stripped}`;
    })
    .join("\n");
  const next = current.slice(0, lineStart) + transformed + current.slice(lineEnd);
  return { next, caret: lineStart + transformed.length };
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

function stripLeadingHashesInNode(el: HTMLElement): void {
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const firstText = walker.nextNode();
  if (firstText && firstText.textContent) {
    firstText.textContent = firstText.textContent.replace(/^#+\s*/, "");
  }
}

function placeCaretStart(el: HTMLElement): void {
  const selection = window.getSelection();
  if (!selection) return;
  const range = document.createRange();
  range.setStart(el, 0);
  range.collapse(true);
  selection.removeAllRanges();
  selection.addRange(range);
}

function detectRenderedFormat(root: HTMLDivElement): ActiveFormat {
  const sel = window.getSelection();
  if (!sel || sel.rangeCount === 0 || !root.contains(sel.anchorNode)) return DEFAULT_FORMAT;
  let style: TextStyle = "p";
  let bold = false;
  let italic = false;
  let current: Node | null = sel.anchorNode;
  while (current && current !== root) {
    if (current.nodeType === Node.ELEMENT_NODE) {
      const tag = (current as HTMLElement).tagName.toLowerCase();
      if (tag === "h1" || tag === "h2" || tag === "h3" || tag === "h4") {
        style = tag[1] as TextStyle;
      } else if (tag === "strong" || tag === "b") {
        bold = true;
      } else if (tag === "em" || tag === "i") {
        italic = true;
      }
    }
    current = current.parentNode;
  }
  return { style, bold, italic };
}

function isWrappedByMarker(before: string, after: string, marker: "**" | "*"): boolean {
  const count = (segment: string) => {
    if (marker === "**") return segment.split("**").length - 1;
    const withoutBold = segment.replace(/\*\*/g, "");
    return withoutBold.split("*").length - 1;
  };
  return count(before) % 2 === 1 && count(after) >= 1;
}

function detectMarkdownFormat(textarea: HTMLTextAreaElement): ActiveFormat {
  const pos = textarea.selectionStart ?? 0;
  const text = textarea.value;
  const lineStart = text.lastIndexOf("\n", Math.max(0, pos - 1)) + 1;
  const nextNewline = text.indexOf("\n", pos);
  const lineEnd = nextNewline === -1 ? text.length : nextNewline;
  const line = text.slice(lineStart, lineEnd);
  const match = /^(#{1,4})(?:\s|$)/.exec(line);
  const style: TextStyle = match ? (String(match[1].length) as TextStyle) : "p";
  const before = text.slice(lineStart, pos);
  const after = text.slice(pos, lineEnd);
  return {
    style,
    bold: isWrappedByMarker(before, after, "**"),
    italic: isWrappedByMarker(before, after, "*"),
  };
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
  const [format, setFormat] = useState<ActiveFormat>(DEFAULT_FORMAT);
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
  const pendingCaretRef = useRef<number | null>(null);
  const hintTimerRef = useRef<number | null>(null);

  const refreshFormat = useCallback(() => {
    if (mode === "markdown" && textareaRef.current) {
      setFormat(detectMarkdownFormat(textareaRef.current));
      return;
    }
    if (mode === "rendered" && editorRef.current) {
      setFormat(detectRenderedFormat(editorRef.current));
    }
  }, [mode]);

  useEffect(() => {
    if (mode !== "markdown" || pendingCaretRef.current === null || !textareaRef.current) return;
    const caret = pendingCaretRef.current;
    pendingCaretRef.current = null;
    textareaRef.current.focus();
    textareaRef.current.setSelectionRange(caret, caret);
    setFormat(detectMarkdownFormat(textareaRef.current));
  }, [mode, value]);

  useEffect(() => {
    if (mode !== "rendered" || !editorRef.current) return;
    if (lastSyncedRef.current === value) return;
    editorRef.current.innerHTML = value ? markdownToHtml(value) : "";
    lastSyncedRef.current = value;
  }, [mode, value]);

  useEffect(() => {
    if (mode !== "rendered") return;
    const onSelectionChange = () => {
      if (editorRef.current) setFormat(detectRenderedFormat(editorRef.current));
    };
    document.addEventListener("selectionchange", onSelectionChange);
    return () => document.removeEventListener("selectionchange", onSelectionChange);
  }, [mode]);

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
      const sel = savedTaSelRef.current ?? {
        start: textareaRef.current?.selectionStart ?? value.length,
        end: textareaRef.current?.selectionEnd ?? value.length,
      };
      const { next, caret } = replaceHeadingLines(value, sel, style);
      pendingCaretRef.current = caret;
      onChange(next);
      savedTaSelRef.current = null;
      setFormat((cur) => ({ ...cur, style }));
      return;
    }
    if (!editorRef.current) return;
    const root = editorRef.current;
    const tag = style === "p" ? "p" : `h${style}`;
    const range = savedRangeRef.current;
    const startBlock = range ? findEnclosingBlock(root, range.startContainer) : null;
    const endBlock = range ? findEnclosingBlock(root, range.endContainer) : null;

    if (startBlock && (!endBlock || startBlock === endBlock)) {
      const replacement = document.createElement(tag);
      while (startBlock.firstChild) replacement.appendChild(startBlock.firstChild);
      stripLeadingHashesInNode(replacement);
      if (!replacement.textContent?.trim()) replacement.innerHTML = "<br>";
      startBlock.replaceWith(replacement);
      root.focus();
      placeCaretStart(replacement);
    } else if (startBlock && endBlock && startBlock !== endBlock) {
      const blocks = Array.from(root.children).filter((el) =>
        ["h1", "h2", "h3", "h4", "p"].includes(el.tagName.toLowerCase()),
      ) as HTMLElement[];
      const startIdx = blocks.indexOf(startBlock);
      const endIdx = blocks.indexOf(endBlock);
      const slice = startIdx !== -1 && endIdx !== -1 ? blocks.slice(startIdx, endIdx + 1) : [startBlock];
      let lastCreated: HTMLElement | null = null;
      for (const blk of slice) {
        const replacement = document.createElement(tag);
        while (blk.firstChild) replacement.appendChild(blk.firstChild);
        stripLeadingHashesInNode(replacement);
        if (!replacement.textContent?.trim()) replacement.innerHTML = "<br>";
        blk.replaceWith(replacement);
        lastCreated = replacement;
      }
      if (lastCreated) {
        root.focus();
        placeCaretStart(lastCreated);
      }
    } else {
      const replacement = document.createElement(tag);
      if (range && !range.collapsed) {
        replacement.textContent = range.toString().replace(/^#+\s*/gm, "");
        range.deleteContents();
        range.insertNode(replacement);
      } else {
        replacement.innerHTML = "<br>";
        root.appendChild(replacement);
      }
      root.focus();
      placeCaretStart(replacement);
    }
    savedRangeRef.current = null;
    setFormat((cur) => ({ ...cur, style }));
    syncFromDom();
  }

  function applyInline(tool: "bold" | "italic", tag: "strong" | "em", marker: "**" | "*") {
    setLinkOpen(false);
    const { text, range, taSel } = getSelectedText();
    if (!text) return showSelectHint(tool);
    clearHint();
    if (mode === "markdown" && taSel) {
      onChange(replaceTextareaSelection(value, taSel, (selected) => `${marker}${selected}${marker}`));
      setFormat((cur) => ({ ...cur, [tool]: true }));
      return;
    }
    if (!editorRef.current || !range) return;
    insertHtmlAtRange(editorRef.current, range, `<${tag}>${escapeText(text)}</${tag}>`);
    setFormat((cur) => ({ ...cur, [tool]: true }));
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

  function handleRenderedKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "Enter" || event.shiftKey || !editorRef.current) return;
    const sel = window.getSelection();
    if (!sel || !sel.anchorNode || sel.rangeCount === 0 || !editorRef.current.contains(sel.anchorNode)) {
      return;
    }
    const block = findEnclosingBlock(editorRef.current, sel.anchorNode);
    if (!block) return;
    const tag = block.tagName.toLowerCase();
    if (tag !== "h1" && tag !== "h2" && tag !== "h3" && tag !== "h4") return;

    event.preventDefault();
    const range = sel.getRangeAt(0);
    range.deleteContents();
    const tailRange = document.createRange();
    tailRange.setStart(range.endContainer, range.endOffset);
    tailRange.setEndAfter(block.lastChild ?? block);
    const tail = tailRange.extractContents();
    const nextHeading = document.createElement(tag);
    nextHeading.appendChild(tail);
    if (!nextHeading.textContent?.trim()) nextHeading.innerHTML = "<br>";
    if (!block.textContent?.trim()) block.innerHTML = "<br>";
    block.after(nextHeading);
    placeCaretStart(nextHeading);
    syncFromDom();
    refreshFormat();
  }

  function handleMarkdownKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== "Enter" || event.shiftKey) return;
    const ta = event.currentTarget;
    const start = ta.selectionStart ?? 0;
    const end = ta.selectionEnd ?? start;
    const lineStart = ta.value.lastIndexOf("\n", Math.max(0, start - 1)) + 1;
    const lineBeforeCaret = ta.value.slice(lineStart, start);
    const match = /^(#{1,4})(?:\s|$)/.exec(lineBeforeCaret);
    if (!match) return;

    event.preventDefault();
    const insert = `\n${match[1]} `;
    const next = ta.value.slice(0, start) + insert + ta.value.slice(end);
    pendingCaretRef.current = start + insert.length;
    onChange(next);
  }

  function handlePaste(event: ClipboardEvent<HTMLDivElement>) {
    const text = event.clipboardData.getData("text/plain");
    if (!text) return;
    event.preventDefault();
    if (!editorRef.current) return;
    const { range } = getSelectedText();
    insertHtmlAtRange(editorRef.current, range, markdownToHtml(text));
    syncFromDom();
    refreshFormat();
  }

  function toggleMode() {
    clearHint();
    setLinkOpen(false);
    if (mode === "rendered" && editorRef.current) {
      const next = htmlToMarkdown(editorRef.current);
      lastSyncedRef.current = next;
      onChange(next);
      setMode("markdown");
      window.requestAnimationFrame(() => {
        if (textareaRef.current) setFormat(detectMarkdownFormat(textareaRef.current));
      });
      return;
    }
    lastSyncedRef.current = null;
    setMode("rendered");
    window.requestAnimationFrame(() => {
      if (editorRef.current) setFormat(detectRenderedFormat(editorRef.current));
    });
  }

  function renderHint(tool: ToolKey) {
    if (hintTool !== tool) return null;
    return (
      <span className="md-hint-bubble" role="status">
        {t("companies.mdSelectTextFirst")}
      </span>
    );
  }

  const styleButtonText = format.style === "p" ? "Tt" : `H${format.style}`;

  return (
    <div className={invalid ? "md-editor is-invalid" : "md-editor"}>
      <div className="md-toolbar" role="toolbar" aria-label={t("companies.mdToolbarLabel")}>
        <div className="md-tool-wrap">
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
                className={
                  format.style === "p"
                    ? "md-tool-btn md-style-btn"
                    : "md-tool-btn md-style-btn is-active"
                }
                aria-label={t("companies.mdHeadingLabel")}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => {
                  setLinkOpen(false);
                  clearHint();
                  const { range, taSel } = getSelectedText();
                  savedRangeRef.current = range;
                  savedTaSelRef.current = taSel;
                  triggerProps.onClick();
                }}
              >
                <span>{styleButtonText}</span>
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
            className={format.bold ? "md-tool-btn is-active" : "md-tool-btn"}
            aria-label={t("companies.mdBold")}
            aria-pressed={format.bold}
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
            className={format.italic ? "md-tool-btn is-active" : "md-tool-btn"}
            aria-label={t("companies.mdItalic")}
            aria-pressed={format.italic}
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
          onInput={() => {
            syncFromDom();
            refreshFormat();
          }}
          onKeyDown={handleRenderedKeyDown}
          onKeyUp={refreshFormat}
          onMouseUp={refreshFormat}
          onFocus={refreshFormat}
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
          onChange={(e) => {
            onChange(e.target.value);
            refreshFormat();
          }}
          onKeyDown={handleMarkdownKeyDown}
          onKeyUp={refreshFormat}
          onMouseUp={refreshFormat}
          onSelect={refreshFormat}
          onClick={refreshFormat}
          onFocus={refreshFormat}
          onBlur={onBlur}
        />
      )}
    </div>
  );
}
