import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ClipboardEvent,
  type KeyboardEvent,
} from "react";
import { Bold, Check, ChevronDown, Copy, Italic, Link2 } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Menu } from "./menu/Menu";
import { htmlToMarkdown, isSafeMarkdownUrl, markdownToHtml } from "./markdownCodec";
import "./IconButton.css";
import "./MarkdownEditor.css";

type EditorMode = "rendered" | "markdown";
type TextStyle = "p" | "1" | "2" | "3" | "4";
type ToolKey = "bold" | "italic" | "link";
type TextareaSelection = { start: number; end: number };
type ActiveFormat = { style: TextStyle; bold: boolean; italic: boolean; list: boolean };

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

const DEFAULT_FORMAT: ActiveFormat = { style: "p", bold: false, italic: false, list: false };
const MAX_HISTORY = 100;

function countWords(text: string): number {
  const trimmed = text.trim();
  return trimmed ? trimmed.split(/\s+/).length : 0;
}

function placeCaretEnd(el: HTMLElement): void {
  const selection = window.getSelection();
  if (!selection) return;
  const range = document.createRange();
  range.selectNodeContents(el);
  range.collapse(false);
  selection.removeAllRanges();
  selection.addRange(range);
}

function escapeText(text: string): string {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function escapeAttr(text: string): string {
  return escapeText(text).replace(/"/g, "&quot;");
}

function expandRangeToWords(range: Range): Range {
  const expanded = range.cloneRange();
  if (expanded.startContainer.nodeType === Node.TEXT_NODE) {
    const text = expanded.startContainer.textContent ?? "";
    let start = expanded.startOffset;
    while (start > 0 && /\S/.test(text[start - 1])) start -= 1;
    expanded.setStart(expanded.startContainer, start);
  }
  if (expanded.endContainer.nodeType === Node.TEXT_NODE) {
    const text = expanded.endContainer.textContent ?? "";
    let end = expanded.endOffset;
    while (end < text.length && /\S/.test(text[end])) end += 1;
    expanded.setEnd(expanded.endContainer, end);
  }
  return expanded;
}

function collectRangeTargets(
  root: HTMLDivElement,
  range: Range,
): Array<{ node: Text; start: number; end: number }> {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const targets: Array<{ node: Text; start: number; end: number }> = [];
  let current = walker.nextNode();
  while (current) {
    const textNode = current as Text;
    if (range.intersectsNode(textNode)) {
      const len = textNode.textContent?.length ?? 0;
      const start = textNode === range.startContainer ? range.startOffset : 0;
      const end = textNode === range.endContainer ? range.endOffset : len;
      if (end > start && textNode.textContent?.slice(start, end).trim()) {
        targets.push({ node: textNode, start, end });
      }
    }
    current = walker.nextNode();
  }
  return targets;
}

function unwrapRangeTextNodes(
  root: HTMLDivElement,
  targets: Array<{ node: Text; start: number; end: number }>,
  sameTags: readonly string[],
): Text | null {
  let firstUnwrapped: Text | null = null;
  for (const { node, start, end } of targets) {
    const existing = findAncestorTag(root, node, sameTags);
    if (!existing) continue;
    const content = node.textContent ?? "";
    if (start === 0 && end === content.length) {
      const plain = document.createTextNode(content);
      existing.replaceWith(plain);
      if (!firstUnwrapped) firstUnwrapped = plain;
    } else {
      const partRange = document.createRange();
      partRange.setStart(node, start);
      partRange.setEnd(node, end);
      const result = splitInlineElement(existing, partRange, null);
      if (!firstUnwrapped && result.nodeType === Node.TEXT_NODE) {
        firstUnwrapped = result as Text;
      }
    }
  }
  return firstUnwrapped;
}

function wrapRangeTextNodes(
  root: HTMLDivElement,
  targets: Array<{ node: Text; start: number; end: number }>,
  tag: "strong" | "em",
  sameTags: readonly string[],
  otherTags: readonly string[],
): HTMLElement | null {
  let firstWrapped: HTMLElement | null = null;
  for (const { node, start, end } of targets) {
    if (findAncestorTag(root, node, sameTags)) continue;
    const content = node.textContent ?? "";
    const before = content.slice(0, start);
    const mid = content.slice(start, end);
    const after = content.slice(end);
    const existingOther = findAncestorTag(root, node, otherTags);
    const el = document.createElement(tag);
    el.textContent = mid;

    if (existingOther && start === 0 && end === content.length) {
      existingOther.replaceWith(el);
    } else if (existingOther) {
      const partRange = document.createRange();
      partRange.setStart(node, start);
      partRange.setEnd(node, end);
      splitInlineElement(existingOther, partRange, tag);
    } else {
      const frag = document.createDocumentFragment();
      if (before) frag.appendChild(document.createTextNode(before));
      frag.appendChild(el);
      if (after) frag.appendChild(document.createTextNode(after));
      node.replaceWith(frag);
    }
    if (!firstWrapped) firstWrapped = el;
  }
  return firstWrapped;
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

function findMarkerBounds(
  current: string,
  sel: TextareaSelection,
  marker: "**" | "*",
): { open: number; close: number; len: number } | null {
  const len = marker.length;
  const selected = current.slice(sel.start, sel.end);
  const isSingleStar = (idx: number) =>
    current[idx] === "*" && current[idx - 1] !== "*" && current[idx + 1] !== "*";

  // Caso 1: los marcadores están incluidos dentro de la selección.
  if (marker === "**" && selected.startsWith("**") && selected.endsWith("**") && selected.length >= 4) {
    return { open: sel.start, close: sel.end - 2, len };
  }
  if (
    marker === "*" &&
    selected.startsWith("*") &&
    selected.endsWith("*") &&
    !selected.startsWith("**") &&
    !selected.endsWith("**") &&
    selected.length >= 2
  ) {
    return { open: sel.start, close: sel.end - 1, len };
  }

  // Caso 2: los marcadores rodean exactamente la selección.
  const wrappedOutside =
    marker === "**"
      ? current.slice(sel.start - 2, sel.start) === "**" &&
        current.slice(sel.end, sel.end + 2) === "**"
      : isSingleStar(sel.start - 1) && isSingleStar(sel.end);
  if (wrappedOutside) {
    return { open: sel.start - len, close: sel.end, len };
  }

  // Caso 3: la selección está dentro de un tramo **...** o *...* en la misma línea.
  const lineStart = current.lastIndexOf("\n", Math.max(0, sel.start - 1)) + 1;
  const nextNewline = current.indexOf("\n", sel.end);
  const lineEnd = nextNewline === -1 ? current.length : nextNewline;
  const before = current.slice(lineStart, sel.start);
  const after = current.slice(sel.end, lineEnd);
  if (isWrappedByMarker(before, after, marker)) {
    const openPos =
      marker === "**"
        ? before.lastIndexOf("**")
        : (() => {
            for (let i = before.length - 1; i >= 0; i -= 1) {
              if (before[i] === "*" && before[i - 1] !== "*" && before[i + 1] !== "*") return i;
            }
            return -1;
          })();
    const closeOffset =
      marker === "**"
        ? after.indexOf("**")
        : (() => {
            for (let i = 0; i < after.length; i += 1) {
              if (after[i] === "*" && after[i - 1] !== "*" && after[i + 1] !== "*") return i;
            }
            return -1;
          })();
    if (openPos !== -1 && closeOffset !== -1) {
      return { open: lineStart + openPos, close: sel.end + closeOffset, len };
    }
  }

  return null;
}

function setExclusiveMarkdownInline(
  current: string,
  sel: TextareaSelection,
  marker: "**" | "*",
): { next: string; active: boolean } {
  const sameBounds = findMarkerBounds(current, sel, marker);
  if (sameBounds) {
    return {
      next:
        current.slice(0, sameBounds.open) +
        current.slice(sameBounds.open + sameBounds.len, sameBounds.close) +
        current.slice(sameBounds.close + sameBounds.len),
      active: false,
    };
  }

  const otherMarker: "**" | "*" = marker === "**" ? "*" : "**";
  const otherBounds = findMarkerBounds(current, sel, otherMarker);
  if (otherBounds) {
    return {
      next:
        current.slice(0, otherBounds.open) +
        marker +
        current.slice(otherBounds.open + otherBounds.len, otherBounds.close) +
        marker +
        current.slice(otherBounds.close + otherBounds.len),
      active: true,
    };
  }

  const clean = current.slice(sel.start, sel.end).replace(/\*/g, "");
  return {
    next: current.slice(0, sel.start) + marker + clean + marker + current.slice(sel.end),
    active: true,
  };
}

function findAncestorTag(
  root: HTMLDivElement,
  node: Node | null,
  tags: readonly string[],
): HTMLElement | null {
  let current: Node | null = node;
  while (current && current !== root) {
    if (current.nodeType === Node.ELEMENT_NODE) {
      const el = current as HTMLElement;
      if (tags.includes(el.tagName.toLowerCase())) return el;
    }
    current = current.parentNode;
  }
  return null;
}

function splitInlineElement(
  el: HTMLElement,
  targetRange: Range,
  nextTag: "strong" | "em" | null,
): HTMLElement | Text {
  const elTag = el.tagName.toLowerCase();
  const beforeRange = document.createRange();
  beforeRange.setStart(el, 0);
  beforeRange.setEnd(targetRange.startContainer, targetRange.startOffset);
  const afterRange = document.createRange();
  afterRange.setStart(targetRange.endContainer, targetRange.endOffset);
  afterRange.setEnd(el, el.childNodes.length);

  const beforeText = beforeRange.toString();
  const midText = targetRange.toString();
  const afterText = afterRange.toString();

  const fragment = document.createDocumentFragment();
  if (beforeText) {
    const beforeEl = document.createElement(elTag);
    beforeEl.textContent = beforeText;
    fragment.appendChild(beforeEl);
  }
  const midNode: HTMLElement | Text = nextTag
    ? (() => {
        const node = document.createElement(nextTag);
        node.textContent = midText;
        return node;
      })()
    : document.createTextNode(midText);
  fragment.appendChild(midNode);
  if (afterText) {
    const afterEl = document.createElement(elTag);
    afterEl.textContent = afterText;
    fragment.appendChild(afterEl);
  }

  el.replaceWith(fragment);
  const sel = window.getSelection();
  if (sel) {
    const caretRange = document.createRange();
    if (midNode.nodeType === Node.TEXT_NODE) {
      caretRange.setStart(midNode, 0);
    } else {
      caretRange.setStart(midNode, 0);
    }
    caretRange.collapse(true);
    sel.removeAllRanges();
    sel.addRange(caretRange);
  }
  return midNode;
}

function exitListItem(li: HTMLElement): void {
  const list = li.parentElement;
  if (!list || list.tagName.toLowerCase() !== "ul") return;
  const p = document.createElement("p");
  while (li.firstChild) p.appendChild(li.firstChild);
  if (!p.textContent?.trim()) p.innerHTML = "<br>";

  const items = Array.from(list.children);
  const idx = items.indexOf(li);
  if (items.length === 1) {
    list.replaceWith(p);
  } else if (idx === 0) {
    list.before(p);
    li.remove();
  } else if (idx === items.length - 1) {
    list.after(p);
    li.remove();
  } else {
    const afterList = document.createElement("ul");
    items.slice(idx + 1).forEach((item) => afterList.appendChild(item));
    li.remove();
    list.after(p, afterList);
  }
  placeCaretStart(p);
}

function applyLiveMarkdown(root: HTMLDivElement): boolean {
  const sel = window.getSelection();
  if (!sel || !sel.isCollapsed || sel.rangeCount === 0 || !root.contains(sel.anchorNode)) {
    return false;
  }
  const node = sel.anchorNode;
  if (!node || node.nodeType !== Node.TEXT_NODE) return false;
  const textNode = node as Text;
  const offset = sel.anchorOffset;
  const full = textNode.textContent ?? "";
  const before = full.slice(0, offset);
  const after = full.slice(offset);

  // Reglas de bloque al inicio de un párrafo/div o texto suelto en la raíz.
  const parent = textNode.parentNode;
  const isDirectText = parent === root;
  const blockEl =
    parent && parent !== root && parent.nodeType === Node.ELEMENT_NODE
      ? (parent as HTMLElement)
      : null;
  const blockTag = blockEl?.tagName.toLowerCase();
  const isLeadingInBlock =
    isDirectText ||
    ((blockTag === "p" || blockTag === "div") && blockEl?.firstChild === textNode);

  if (isLeadingInBlock) {
    const headingMatch = /^(#{1,4})\s/.exec(full);
    if (headingMatch && offset >= headingMatch[0].length) {
      const level = headingMatch[1].length;
      const heading = document.createElement(`h${level}`);
      const rest = full.slice(headingMatch[0].length);
      const nextText = document.createTextNode(rest);
      heading.appendChild(rest ? nextText : document.createElement("br"));
      if (isDirectText) {
        textNode.replaceWith(heading);
      } else if (blockEl) {
        while (blockEl.firstChild && blockEl.firstChild !== textNode) blockEl.firstChild.remove();
        blockEl.firstChild?.remove();
        heading.insertBefore(rest ? nextText : document.createElement("br"), heading.firstChild);
        if (heading.childNodes.length > 1 && !rest) heading.lastChild?.remove();
        while (blockEl.firstChild) heading.appendChild(blockEl.firstChild);
        blockEl.replaceWith(heading);
      }
      const nextRange = document.createRange();
      if (rest) {
        nextRange.setStart(nextText, Math.max(0, offset - headingMatch[0].length));
      } else {
        nextRange.setStart(heading, 0);
      }
      nextRange.collapse(true);
      sel.removeAllRanges();
      sel.addRange(nextRange);
      return true;
    }

    const listMatch = /^[-*]\s/.exec(full);
    if (listMatch && offset >= listMatch[0].length) {
      const ul = document.createElement("ul");
      const li = document.createElement("li");
      const rest = full.slice(listMatch[0].length);
      const nextText = document.createTextNode(rest);
      li.appendChild(rest ? nextText : document.createElement("br"));
      ul.appendChild(li);
      if (isDirectText) {
        textNode.replaceWith(ul);
      } else if (blockEl) {
        blockEl.replaceWith(ul);
      }
      const nextRange = document.createRange();
      if (rest) {
        nextRange.setStart(nextText, Math.max(0, offset - listMatch[0].length));
      } else {
        nextRange.setStart(li, 0);
      }
      nextRange.collapse(true);
      sel.removeAllRanges();
      sel.addRange(nextRange);
      return true;
    }
  }

  // Reglas en línea: vínculo, negrita y cursiva al completar la marca de cierre.
  const replaceInline = (matchStart: number, el: HTMLElement) => {
    const prefixNode = document.createTextNode(before.slice(0, matchStart));
    const suffixNode = document.createTextNode(after);
    const parentNode = textNode.parentNode;
    if (!parentNode) return false;
    if (prefixNode.textContent) parentNode.insertBefore(prefixNode, textNode);
    parentNode.insertBefore(el, textNode);
    parentNode.insertBefore(suffixNode, textNode);
    parentNode.removeChild(textNode);
    const nextRange = document.createRange();
    nextRange.setStart(suffixNode, 0);
    nextRange.collapse(true);
    sel.removeAllRanges();
    sel.addRange(nextRange);
    return true;
  };

  const linkMatch = /\[([^\]]+)\]\(([^)\s]+)\)$/.exec(before);
  if (linkMatch && isSafeMarkdownUrl(linkMatch[2])) {
    const anchor = document.createElement("a");
    anchor.href = linkMatch[2].trim();
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    anchor.textContent = linkMatch[1];
    return replaceInline(linkMatch.index, anchor);
  }

  const boldMatch = /\*\*([^*\n]+)\*\*$/.exec(before);
  if (boldMatch) {
    const strong = document.createElement("strong");
    strong.textContent = boldMatch[1];
    return replaceInline(boldMatch.index, strong);
  }

  const italicMatch = /(^|[^*])\*([^*\n]+)\*$/.exec(before);
  if (italicMatch) {
    const em = document.createElement("em");
    em.textContent = italicMatch[2];
    return replaceInline(italicMatch.index + italicMatch[1].length, em);
  }

  return false;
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
      if (style === "p") return line.replace(/^#+\s*/, "");
      const stripped = line.replace(/^#+\s*/, "").replace(/^[-*]\s+/, "").replace(/\*/g, "");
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
  let list = false;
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
      } else if (tag === "li" || tag === "ul") {
        list = true;
      }
    }
    current = current.parentNode;
  }
  return { style, bold, italic, list };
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
    list: /^[-*](?:\s|$)/.test(line),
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
  const [copied, setCopied] = useState(false);
  const editorRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const linkInputRef = useRef<HTMLInputElement>(null);
  const linkWrapRef = useRef<HTMLDivElement>(null);
  const lastSyncedRef = useRef<string | null>(null);
  const lastPlainRef = useRef<string>("");
  const isRestoringRef = useRef(false);
  const historyRef = useRef<{ entries: string[]; index: number }>({
    entries: value ? ["", value] : [""],
    index: value ? 1 : 0,
  });
  const savedRangeRef = useRef<Range | null>(null);
  const savedTaSelRef = useRef<TextareaSelection | null>(null);
  const pendingCaretRef = useRef<number | null>(null);
  const hintTimerRef = useRef<number | null>(null);
  const copyTimerRef = useRef<number | null>(null);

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
    lastPlainRef.current = editorRef.current.textContent ?? "";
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
      if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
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

  function pushHistory(snapshot: string) {
    if (isRestoringRef.current) return;
    const history = historyRef.current;
    if (history.entries[history.index] === snapshot) return;
    const truncated = history.entries.slice(0, history.index + 1);
    truncated.push(snapshot);
    if (truncated.length > MAX_HISTORY) {
      truncated.shift();
    }
    history.entries = truncated;
    history.index = truncated.length - 1;
  }

  function applyHistoryEntry(targetMd: string) {
    if (!editorRef.current) return;
    isRestoringRef.current = true;
    editorRef.current.innerHTML = targetMd ? markdownToHtml(targetMd) : "";
    lastSyncedRef.current = targetMd;
    lastPlainRef.current = editorRef.current.textContent ?? "";
    onChange(targetMd);
    editorRef.current.focus();
    placeCaretEnd(editorRef.current);
    refreshFormat();
    isRestoringRef.current = false;
  }

  function undo() {
    if (!editorRef.current || mode !== "rendered") return;
    const history = historyRef.current;
    const currentMd = htmlToMarkdown(editorRef.current);
    const atTip = history.index === history.entries.length - 1;
    // Solo se añade el estado sin guardar si estamos al final del historial;
    // en medio del historial Ctrl+Z nunca trunca ni borra los estados hacia adelante.
    if (atTip && currentMd !== history.entries[history.index]) {
      const targetIndex = history.index;
      const nextEntries = history.entries.slice();
      nextEntries.push(currentMd);
      if (nextEntries.length > MAX_HISTORY) {
        nextEntries.shift();
        history.entries = nextEntries;
        history.index = Math.max(0, targetIndex - 1);
      } else {
        history.entries = nextEntries;
        history.index = targetIndex;
      }
      applyHistoryEntry(history.entries[history.index]);
      return;
    }
    if (history.index <= 0) return;
    history.index -= 1;
    applyHistoryEntry(history.entries[history.index]);
  }

  function redo() {
    if (mode !== "rendered") return;
    const history = historyRef.current;
    if (history.index >= history.entries.length - 1) return;
    history.index += 1;
    applyHistoryEntry(history.entries[history.index]);
  }

  function syncFromDom(recordHistory = true) {
    if (!editorRef.current) return;
    const prevMd = lastSyncedRef.current ?? "";
    const next = htmlToMarkdown(editorRef.current);
    if (recordHistory && !isRestoringRef.current) {
      const history = historyRef.current;
      // Si había texto sin guardar antes de aplicar bold/italic/link/list/título, conservarlo.
      if (prevMd !== history.entries[history.index] && prevMd !== next) {
        pushHistory(prevMd);
      }
      pushHistory(next);
    }
    lastSyncedRef.current = next;
    lastPlainRef.current = editorRef.current.textContent ?? "";
    onChange(next);
  }

  function handleRenderedInput() {
    if (!editorRef.current || isRestoringRef.current) return;
    const prevMd = lastSyncedRef.current ?? "";
    const prevPlain = lastPlainRef.current;
    const autoFormatted = applyLiveMarkdown(editorRef.current);
    const nextMd = htmlToMarkdown(editorRef.current);
    const nextPlain = editorRef.current.textContent ?? "";

    const prevWords = countWords(prevPlain);
    const nextWords = countWords(nextPlain);
    const endedWord =
      /\s$/.test(nextPlain) &&
      nextWords > 0 &&
      (!/\s$/.test(prevPlain) || nextWords > prevWords);
    const deletedWord = nextWords < prevWords;

    if (autoFormatted || endedWord) {
      pushHistory(nextMd);
    } else if (deletedWord) {
      pushHistory(prevMd);
      pushHistory(nextMd);
    }

    lastSyncedRef.current = nextMd;
    lastPlainRef.current = nextPlain;
    onChange(nextMd);
    refreshFormat();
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
      setFormat((cur) =>
        style === "p" ? { ...cur, style } : { style, bold: false, italic: false, list: false },
      );
      return;
    }
    if (!editorRef.current) return;
    const root = editorRef.current;
    const tag = style === "p" ? "p" : `h${style}`;
    const range = savedRangeRef.current;
    const enclosingLi =
      style !== "p" && range
        ? findAncestorTag(root, range.startContainer, ["li"])
        : null;
    if (enclosingLi) {
      const clean = (enclosingLi.textContent ?? "").replace(/^#+\s*/, "");
      exitListItem(enclosingLi);
      const heading = document.createElement(tag);
      heading.textContent = clean;
      if (!clean.trim()) heading.innerHTML = "<br>";
      const currentBlock = findEnclosingBlock(root, window.getSelection()?.anchorNode ?? root);
      if (currentBlock) {
        currentBlock.replaceWith(heading);
      } else {
        root.appendChild(heading);
      }
      root.focus();
      placeCaretStart(heading);
      savedRangeRef.current = null;
      setFormat({ style, bold: false, italic: false, list: false });
      syncFromDom();
      return;
    }
    const startBlock = range ? findEnclosingBlock(root, range.startContainer) : null;
    const endBlock = range ? findEnclosingBlock(root, range.endContainer) : null;

    if (startBlock && (!endBlock || startBlock === endBlock)) {
      const replacement = document.createElement(tag);
      if (style === "p") {
        while (startBlock.firstChild) replacement.appendChild(startBlock.firstChild);
        stripLeadingHashesInNode(replacement);
      } else {
        replacement.textContent = (startBlock.textContent ?? "").replace(/^#+\s*/, "");
      }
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
        if (style === "p") {
          while (blk.firstChild) replacement.appendChild(blk.firstChild);
          stripLeadingHashesInNode(replacement);
        } else {
          replacement.textContent = (blk.textContent ?? "").replace(/^#+\s*/, "");
        }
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
    setFormat((cur) =>
      style === "p" ? { ...cur, style } : { style, bold: false, italic: false, list: false },
    );
    syncFromDom();
  }

  function applyInline(tool: "bold" | "italic", tag: "strong" | "em", marker: "**" | "*") {
    setLinkOpen(false);
    const { text, range, taSel } = getSelectedText();
    if (mode === "markdown" && taSel) {
      if (!text) return showSelectHint(tool);
      clearHint();
      let baseValue = value;
      let adjustedSel = taSel;
      const lineStart = value.lastIndexOf("\n", Math.max(0, taSel.start - 1)) + 1;
      const headingMatch = /^(#{1,4})\s*/.exec(value.slice(lineStart));
      if (headingMatch) {
        const prefixLen = headingMatch[0].length;
        baseValue = value.slice(0, lineStart) + value.slice(lineStart + prefixLen);
        adjustedSel = {
          start: Math.max(lineStart, taSel.start - prefixLen),
          end: Math.max(lineStart, taSel.end - prefixLen),
        };
      }
      const { next, active } = setExclusiveMarkdownInline(baseValue, adjustedSel, marker);
      onChange(next);
      setFormat((cur) => ({
        ...cur,
        style: "p",
        bold: tool === "bold" ? active : false,
        italic: tool === "italic" ? active : false,
      }));
      return;
    }
    if (!editorRef.current || !range) return showSelectHint(tool);
    const expanded = expandRangeToWords(range);
    const expandedText = expanded.toString();
    if (!expandedText.trim()) return showSelectHint(tool);
    clearHint();
    const headingBlock = findAncestorTag(editorRef.current, expanded.commonAncestorContainer, [
      "h1",
      "h2",
      "h3",
      "h4",
    ]);
    if (headingBlock) {
      const p = document.createElement("p");
      const clean = (headingBlock.textContent ?? "").replace(/^#+\s*/, "");
      const inlineEl = document.createElement(tag);
      inlineEl.textContent = clean;
      p.appendChild(inlineEl);
      headingBlock.replaceWith(p);
      editorRef.current.focus();
      placeCaretStart(inlineEl);
      setFormat((cur) => ({
        ...cur,
        style: "p",
        bold: tool === "bold",
        italic: tool === "italic",
      }));
      syncFromDom();
      return;
    }
    const tags = tag === "strong" ? ["strong", "b"] : ["em", "i"];
    const otherTags = tag === "strong" ? ["em", "i"] : ["strong", "b"];
    const targets = collectRangeTargets(editorRef.current, expanded);
    const allAlreadySame =
      targets.length > 0 &&
      targets.every(({ node }) => Boolean(findAncestorTag(editorRef.current!, node, tags)));
    if (allAlreadySame) {
      editorRef.current.focus();
      const plain = unwrapRangeTextNodes(editorRef.current, targets, tags);
      if (plain) {
        const sel = window.getSelection();
        if (sel) {
          const caret = document.createRange();
          caret.setStart(plain, 0);
          caret.collapse(true);
          sel.removeAllRanges();
          sel.addRange(caret);
        }
      }
      setFormat((cur) => ({ ...cur, bold: false, italic: false }));
      syncFromDom();
      return;
    }
    const existing = findAncestorTag(editorRef.current, expanded.commonAncestorContainer, tags);
    if (existing) {
      editorRef.current.focus();
      splitInlineElement(existing, expanded, null);
      setFormat((cur) => ({ ...cur, bold: false, italic: false }));
      syncFromDom();
      return;
    }
    const otherExisting = findAncestorTag(
      editorRef.current,
      expanded.commonAncestorContainer,
      otherTags,
    );
    if (otherExisting) {
      editorRef.current.focus();
      splitInlineElement(otherExisting, expanded, tag);
      setFormat((cur) => ({
        ...cur,
        bold: tool === "bold",
        italic: tool === "italic",
      }));
      syncFromDom();
      return;
    }
    editorRef.current.focus();
    const wrapped = wrapRangeTextNodes(editorRef.current, targets, tag, tags, otherTags);
    if (wrapped) placeCaretStart(wrapped);
    setFormat((cur) => ({
      ...cur,
      bold: tool === "bold",
      italic: tool === "italic",
    }));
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
    savedRangeRef.current = range ? expandRangeToWords(range) : null;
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
        onChange(
          replaceTextareaSelection(value, sel, (label) => `[${label.replace(/\*/g, "")}](${url})`),
        );
      }
      savedTaSelRef.current = null;
    } else if (editorRef.current && savedRangeRef.current) {
      const label = savedRangeRef.current.toString();
      const inlineParent = findAncestorTag(
        editorRef.current,
        savedRangeRef.current.commonAncestorContainer,
        ["strong", "b", "em", "i"],
      );
      if (inlineParent) {
        const anchor = document.createElement("a");
        anchor.href = url;
        anchor.target = "_blank";
        anchor.rel = "noopener noreferrer";
        anchor.textContent = inlineParent.textContent ?? label;
        inlineParent.replaceWith(anchor);
        editorRef.current.focus();
      } else {
        insertHtmlAtRange(
          editorRef.current,
          savedRangeRef.current,
          `<a href="${escapeAttr(url)}" target="_blank" rel="noopener noreferrer">${escapeText(label)}</a>`,
        );
      }
      savedRangeRef.current = null;
      setFormat((cur) => ({ ...cur, bold: false, italic: false }));
      syncFromDom();
    }
    setLinkOpen(false);
    setLinkUrl("");
    setLinkError(null);
  }

  function handleEditorKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (mode !== "rendered" || event.target === linkInputRef.current) return;
    if ((event.ctrlKey || event.metaKey) && !event.altKey) {
      const key = event.key.toLowerCase();
      if (key === "z" && !event.shiftKey) {
        event.preventDefault();
        undo();
        return;
      }
      if (key === "y" || (key === "z" && event.shiftKey)) {
        event.preventDefault();
        redo();
      }
    }
  }

  function handleRenderedKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!editorRef.current) return;
    const sel = window.getSelection();
    if (!sel || !sel.anchorNode || sel.rangeCount === 0 || !editorRef.current.contains(sel.anchorNode)) {
      return;
    }

    if (
      event.key === "Backspace" &&
      !event.ctrlKey &&
      !event.metaKey &&
      !event.altKey &&
      sel.isCollapsed
    ) {
      const li = findAncestorTag(editorRef.current, sel.anchorNode, ["li"]);
      const list = li?.parentElement;
      if (li && list && list.tagName.toLowerCase() === "ul") {
        const range = sel.getRangeAt(0);
        const beforeRange = document.createRange();
        beforeRange.setStart(li, 0);
        beforeRange.setEnd(range.startContainer, range.startOffset);
        if (beforeRange.toString().length === 0) {
          event.preventDefault();
          const p = document.createElement("p");
          while (li.firstChild) p.appendChild(li.firstChild);
          if (!p.textContent?.trim()) p.innerHTML = "<br>";
          const items = Array.from(list.children);
          const idx = items.indexOf(li);
          if (items.length === 1) {
            list.replaceWith(p);
          } else if (idx === 0) {
            list.before(p);
            li.remove();
          } else if (idx === items.length - 1) {
            list.after(p);
            li.remove();
          } else {
            const afterList = document.createElement("ul");
            items.slice(idx + 1).forEach((item) => afterList.appendChild(item));
            li.remove();
            list.after(p, afterList);
          }
          placeCaretStart(p);
          syncFromDom(true);
          refreshFormat();
          return;
        }
      }
    }

    if (event.key !== "Enter" || event.shiftKey) return;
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
    setCopied(false);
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

  function handleCopy() {
    const copyPromise = navigator.clipboard?.writeText(value);
    if (copyPromise) void copyPromise.catch(() => {});
    setCopied(true);
    if (copyTimerRef.current !== null) window.clearTimeout(copyTimerRef.current);
    copyTimerRef.current = window.setTimeout(() => setCopied(false), 2000);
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
  const isReadOnly = mode === "markdown";

  return (
    <div
      className={invalid ? "md-editor is-invalid" : "md-editor"}
      onKeyDown={handleEditorKeyDown}
    >
      <div className="md-toolbar" role="toolbar" aria-label={t("companies.mdToolbarLabel")}>
        {isReadOnly ? (
          <span className="md-tool-wrap">
            <button
              type="button"
              className="md-tool-btn md-copy-btn"
              aria-label={copied ? t("companies.mdCopied") : t("companies.mdCopy")}
              onClick={handleCopy}
            >
              {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
            </button>
            <span className="icon-btn-tip md-tool-tip-start" aria-hidden="true">
              {copied ? t("companies.mdCopied") : t("companies.mdCopy")}
            </span>
          </span>
        ) : (
          <>
            <div className="md-tool-wrap">
              <Menu
                label={t("companies.mdHeadingLabel")}
                options={headingOptions}
                onSelect={(val) => applyTextStyle(val as TextStyle)}
                align="left"
                placement="down"
                portal
                renderTrigger={(triggerProps) => (
                  <>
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
                        savedRangeRef.current = range ? expandRangeToWords(range) : null;
                        savedTaSelRef.current = taSel;
                        triggerProps.onClick();
                      }}
                    >
                      <span>{styleButtonText}</span>
                      <ChevronDown aria-hidden="true" />
                    </button>
                    <span className="icon-btn-tip md-tool-tip-start" aria-hidden="true">
                      {t("companies.mdHeadingLabel")}
                    </span>
                  </>
                )}
              />
            </div>
            <span className="md-tool-sep" aria-hidden="true" />
            <div className="md-tool-wrap">
              {renderHint("bold")}
              <button
                type="button"
                className={[
                  "md-tool-btn",
                  format.bold ? "is-active" : "",
                  hintTool === "bold" ? "is-hint-open" : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
                aria-label={t("companies.mdBold")}
                aria-pressed={format.bold}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => applyInline("bold", "strong", "**")}
              >
                <Bold aria-hidden="true" />
              </button>
              <span className="icon-btn-tip" aria-hidden="true">
                {t("companies.mdBold")}
              </span>
            </div>
            <div className="md-tool-wrap">
              {renderHint("italic")}
              <button
                type="button"
                className={[
                  "md-tool-btn",
                  format.italic ? "is-active" : "",
                  hintTool === "italic" ? "is-hint-open" : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
                aria-label={t("companies.mdItalic")}
                aria-pressed={format.italic}
                onMouseDown={(e) => e.preventDefault()}
                onClick={() => applyInline("italic", "em", "*")}
              >
                <Italic aria-hidden="true" />
              </button>
              <span className="icon-btn-tip" aria-hidden="true">
                {t("companies.mdItalic")}
              </span>
            </div>
            <span className="md-tool-sep" aria-hidden="true" />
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
                className={[
                  "md-tool-btn",
                  linkOpen ? "is-popover-open" : "",
                  hintTool === "link" ? "is-hint-open" : "",
                ]
                  .filter(Boolean)
                  .join(" ")}
                aria-label={t("companies.mdLink")}
                onMouseDown={(e) => e.preventDefault()}
                onClick={handleLinkButtonClick}
              >
                <Link2 aria-hidden="true" />
              </button>
              <span className="icon-btn-tip" aria-hidden="true">
                {t("companies.mdLink")}
              </span>
            </div>
          </>
        )}
        <span className="md-tool-wrap md-mode-wrap">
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
          <span className="icon-btn-tip icon-btn-tip-end" aria-hidden="true">
            {mode === "rendered"
              ? t("companies.mdSwitchToMarkdown")
              : t("companies.mdSwitchToRendered")}
          </span>
        </span>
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
          onBeforeInput={(event) => {
            const native = event.nativeEvent as InputEvent;
            if (native.inputType === "historyUndo") {
              event.preventDefault();
              undo();
            } else if (native.inputType === "historyRedo") {
              event.preventDefault();
              redo();
            }
          }}
          onInput={handleRenderedInput}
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
          readOnly
          aria-invalid={invalid ? true : undefined}
          aria-describedby={describedBy}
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
