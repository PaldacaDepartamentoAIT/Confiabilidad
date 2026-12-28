const SAFE_URL_RE = /^(https?:\/\/|mailto:)/i;
const MARKDOWN_HINT_RE =
  /(^|\n)(#{1,6}\s|[-*]\s|\d+[.)]\s|>\s?|```|~~~|(?:-{3,}|\*{3,}|_{3,})\s*$|\|[^|\n]+\|)|\*\*[^*]+\*\*|__[^_]+__|~~[^~]+~~|`[^`]+`|\*[^*]+\*|\[[^\]]+\]\([^)]+\)/;

export type TableAlign = "left" | "center" | "right" | null;

export function isSafeMarkdownUrl(url: string | undefined | null): url is string {
  return typeof url === "string" && SAFE_URL_RE.test(url.trim());
}

export function looksLikeMarkdown(text: string): boolean {
  return MARKDOWN_HINT_RE.test(text);
}

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function splitTableCells(line: string): string[] {
  const cells: string[] = [];
  let current = "";
  for (let i = 0; i < line.length; i += 1) {
    if (line[i] === "\\" && line[i + 1] === "|") {
      current += "|";
      i += 1;
      continue;
    }
    if (line[i] === "|") {
      cells.push(current);
      current = "";
      continue;
    }
    current += line[i];
  }
  cells.push(current);
  if (cells.length > 0 && !cells[0].trim()) cells.shift();
  if (cells.length > 0 && !cells[cells.length - 1].trim()) cells.pop();
  return cells.map((cell) => cell.trim());
}

export function parseTableAlignments(line: string, expectedCols = 0): TableAlign[] | null {
  if (!line.includes("|")) return null;
  const cells = splitTableCells(line);
  if (cells.length === 0) return null;
  if (expectedCols > 0 && cells.length !== expectedCols) return null;
  const aligns: TableAlign[] = [];
  for (const cell of cells) {
    if (!/^:?-{1,}:?$/.test(cell)) return null;
    const left = cell.startsWith(":");
    const right = cell.endsWith(":");
    if (left && right) aligns.push("center");
    else if (right) aligns.push("right");
    else if (left) aligns.push("left");
    else aligns.push(null);
  }
  return aligns;
}

function applyEmphasisAndStrike(escapedText: string): string {
  return escapedText
    .replace(/\*\*\*([^*\n]+)\*\*\*/g, "<strong><em>$1</em></strong>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/__([^_\n]+)__/g, "<strong>$1</strong>")
    .replace(/~~([^~\n]+)~~/g, "<del>$1</del>")
    .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>")
    .replace(/(^|[^\w*])_([^_\n]+)_(?=[^\w]|$)/g, "$1<em>$2</em>");
}

function renderInline(raw: string): string {
  const tokens: string[] = [];
  const stash = (html: string) => {
    const id = tokens.length;
    tokens.push(html);
    return `\uE000MDT${id}\uE001`;
  };

  let text = raw.replace(/`([^`\n]+)`/g, (_, code: string) =>
    stash(`<code>${escapeHtml(code)}</code>`),
  );

  text = escapeHtml(text).replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label: string, url: string) => {
    const unescapedUrl = url.replace(/&amp;/g, "&");
    const renderedLabel = applyEmphasisAndStrike(label);
    if (!isSafeMarkdownUrl(unescapedUrl)) return renderedLabel;
    return stash(
      `<a href="${escapeHtml(unescapedUrl.trim())}" target="_blank" rel="noopener noreferrer">${renderedLabel}</a>`,
    );
  });

  text = applyEmphasisAndStrike(text);
  return text.replace(/\uE000MDT(\d+)\uE001/g, (_, index: string) => tokens[Number(index)] ?? "");
}

function isHorizontalRule(trimmed: string): boolean {
  return /^(?:-\s*){3,}$|^(?:\*\s*){3,}$|^(?:_\s*){3,}$/.test(trimmed);
}

function cellAlignAttr(align: TableAlign): string {
  return align ? ` style="text-align:${align}"` : "";
}

export function markdownToHtml(markdown: string): string {
  const lines = markdown.replace(/\r\n?/g, "\n").split("\n");
  const out: string[] = [];
  let listType: "ul" | "ol" | null = null;
  let listStart = 1;
  let listItems: string[] = [];
  let paragraph: string[] = [];

  const flushParagraph = () => {
    if (paragraph.length === 0) return;
    out.push(`<p>${paragraph.map(renderInline).join("<br>")}</p>`);
    paragraph = [];
  };

  const flushList = () => {
    if (listItems.length === 0 || !listType) return;
    const startAttr = listType === "ol" && listStart !== 1 ? ` start="${listStart}"` : "";
    out.push(
      `<${listType}${startAttr}>${listItems
        .map((item) => `<li>${item ? renderInline(item) : "<br>"}</li>`)
        .join("")}</${listType}>`,
    );
    listItems = [];
    listType = null;
    listStart = 1;
  };

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      flushParagraph();
      flushList();
      continue;
    }

    const fenceMatch = /^(```|~~~)([^`~]*)$/.exec(trimmed);
    if (fenceMatch) {
      flushParagraph();
      flushList();
      const fence = fenceMatch[1];
      const codeLines: string[] = [];
      let j = i + 1;
      while (j < lines.length && !lines[j].trim().startsWith(fence)) {
        codeLines.push(lines[j]);
        j += 1;
      }
      out.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
      i = j;
      continue;
    }

    if (paragraph.length === 1 && (/^=+\s*$/.test(trimmed) || /^-+\s*$/.test(trimmed))) {
      const level = trimmed.startsWith("=") ? 1 : 2;
      const headingText = paragraph[0].trim();
      paragraph = [];
      out.push(`<h${level}>${headingText ? renderInline(headingText) : "<br>"}</h${level}>`);
      continue;
    }

    if (isHorizontalRule(trimmed)) {
      flushParagraph();
      flushList();
      out.push("<hr>");
      continue;
    }

    const headingMatch = /^(#{1,6})(?:\s+(.*))?$/.exec(trimmed);
    if (headingMatch) {
      flushParagraph();
      flushList();
      const level = headingMatch[1].length;
      const content = headingMatch[2] ?? "";
      out.push(`<h${level}>${content ? renderInline(content) : "<br>"}</h${level}>`);
      continue;
    }

    if (line.includes("|") && i + 1 < lines.length) {
      const headerCells = splitTableCells(line);
      const aligns =
        headerCells.length > 0 ? parseTableAlignments(lines[i + 1], headerCells.length) : null;
      if (aligns) {
        flushParagraph();
        flushList();
        const ths = headerCells
          .map((cell, idx) => `<th${cellAlignAttr(aligns[idx])}>${renderInline(cell)}</th>`)
          .join("");
        const bodyRows: string[] = [];
        let j = i + 2;
        while (j < lines.length) {
          const rowLine = lines[j];
          const rowTrimmed = rowLine.trim();
          if (
            !rowTrimmed ||
            !rowLine.includes("|") ||
            isHorizontalRule(rowTrimmed) ||
            /^(#{1,6})(?:\s|$)|^>\s?|^(```|~~~)/.test(rowTrimmed)
          ) {
            break;
          }
          const rawCells = splitTableCells(rowLine);
          const tds = aligns
            .map(
              (align, idx) =>
                `<td${cellAlignAttr(align)}>${renderInline(rawCells[idx] ?? "")}</td>`,
            )
            .join("");
          bodyRows.push(`<tr>${tds}</tr>`);
          j += 1;
        }
        const tbody = bodyRows.length > 0 ? `<tbody>${bodyRows.join("")}</tbody>` : "";
        out.push(`<table><thead><tr>${ths}</tr></thead>${tbody}</table>`);
        i = j - 1;
        continue;
      }
    }

    if (/^>\s?/.test(trimmed)) {
      flushParagraph();
      flushList();
      const quoteLines: string[] = [];
      let j = i;
      while (j < lines.length && /^>\s?/.test(lines[j].trim())) {
        quoteLines.push(lines[j].trim().replace(/^>\s?/, ""));
        j += 1;
      }
      out.push(`<blockquote>${markdownToHtml(quoteLines.join("\n"))}</blockquote>`);
      i = j - 1;
      continue;
    }

    const ulMatch = /^[-*](?:\s+(.*))?$/.exec(trimmed);
    if (ulMatch) {
      flushParagraph();
      if (listType !== "ul") flushList();
      listType = "ul";
      listItems.push(ulMatch[1] ?? "");
      continue;
    }

    const olMatch = /^(\d+)[.)](?:\s+(.*))?$/.exec(trimmed);
    if (olMatch) {
      flushParagraph();
      if (listType !== "ol") {
        flushList();
        listStart = Number(olMatch[1]) || 1;
      }
      listType = "ol";
      listItems.push(olMatch[2] ?? "");
      continue;
    }

    flushList();
    paragraph.push(line);
  }

  flushParagraph();
  flushList();
  return out.join("");
}

const BLOCK_TAGS = new Set([
  "h1",
  "h2",
  "h3",
  "h4",
  "h5",
  "h6",
  "p",
  "div",
  "ul",
  "ol",
  "table",
  "pre",
  "blockquote",
  "hr",
]);

function serializeChildren(node: Node): string {
  let result = "";
  node.childNodes.forEach((child) => {
    const chunk = serializeNode(child);
    if (!chunk) return;
    if (
      child.nodeType === Node.ELEMENT_NODE &&
      BLOCK_TAGS.has((child as HTMLElement).tagName.toLowerCase()) &&
      result.length > 0 &&
      !result.endsWith("\n")
    ) {
      result += "\n\n";
    }
    result += chunk;
  });
  return result;
}

function wrapWordsWithMarker(text: string, marker: "**" | "*"): string {
  const clean = text.replace(/\*/g, "");
  if (!clean.trim()) return clean;
  return clean
    .split(/(\s+)/)
    .map((part) => (!part || /^\s+$/.test(part) ? part : `${marker}${part}${marker}`))
    .join("");
}

function alignmentSeparator(cell: HTMLElement): string {
  const align = cell.style.textAlign || cell.getAttribute("align") || "";
  if (align === "left") return ":---";
  if (align === "center") return ":---:";
  if (align === "right") return "---:";
  return "---";
}

function serializeTable(table: HTMLElement): string {
  const rows = Array.from(table.querySelectorAll("tr"));
  if (rows.length === 0) return "";
  const formatRow = (row: HTMLTableRowElement) => {
    const cells = Array.from(row.children).filter((c) => {
      const tag = c.tagName.toLowerCase();
      return tag === "th" || tag === "td";
    }) as HTMLElement[];
    const values = cells.map((cell) =>
      serializeChildren(cell).replace(/\n+/g, " ").trim().replace(/\|/g, "\\|"),
    );
    return { cells, line: `| ${values.join(" | ")} |` };
  };
  const header = formatRow(rows[0]);
  if (header.cells.length === 0) return "";
  const separator = `| ${header.cells.map(alignmentSeparator).join(" | ")} |`;
  const body = rows.slice(1).map((row) => formatRow(row).line);
  return `${[header.line, separator, ...body].join("\n")}\n\n`;
}

function serializeList(el: HTMLElement, ordered: boolean): string {
  const start = ordered ? Number(el.getAttribute("start") || "1") || 1 : 0;
  const items = Array.from(el.children)
    .filter((child) => child.tagName.toLowerCase() === "li")
    .map((li, idx) => {
      const text = serializeChildren(li).trim();
      if (ordered) return `${start + idx}. ${text}`;
      return text ? `- ${text}` : "- ";
    });
  return items.length ? `${items.join("\n")}\n\n` : "";
}

function serializeNode(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent ?? "";
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return "";

  const el = node as HTMLElement;
  const tag = el.tagName.toLowerCase();

  if (tag === "pre") {
    const code = (el.textContent ?? "").replace(/\n$/, "");
    return `\`\`\`\n${code}\n\`\`\`\n\n`;
  }
  if (tag === "hr") return "---\n\n";
  if (tag === "table") return serializeTable(el);

  const inner = serializeChildren(el);
  if (/^h[1-6]$/.test(tag)) return `${"#".repeat(Number(tag[1]))} ${inner.trim()}\n\n`;

  switch (tag) {
    case "p":
    case "div":
      return inner.trim() ? `${inner.trim()}\n\n` : "";
    case "br":
      return "\n";
    case "blockquote": {
      const content = inner.trim();
      if (!content) return "";
      return `${content
        .split("\n")
        .map((line) => (line ? `> ${line}` : ">"))
        .join("\n")}\n\n`;
    }
    case "strong":
    case "b":
      return inner ? wrapWordsWithMarker(inner, "**") : "";
    case "em":
    case "i":
      return inner ? wrapWordsWithMarker(inner, "*") : "";
    case "del":
    case "s":
      return inner ? `~~${inner}~~` : "";
    case "code":
      return inner ? `\`${inner}\`` : "";
    case "a": {
      const href = el.getAttribute("href");
      return isSafeMarkdownUrl(href) ? `[${inner}](${href.trim()})` : inner;
    }
    case "ul":
    case "ol":
      return serializeList(el, tag === "ol");
    case "li":
      return `- ${inner.trim()}\n`;
    default:
      return inner;
  }
}

export function htmlToMarkdown(root: Node): string {
  return serializeChildren(root)
    .replace(/\n{3,}/g, "\n\n")
    .replace(/^\n+|\n+$/g, "");
}
