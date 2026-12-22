const SAFE_URL_RE = /^(https?:\/\/|mailto:)/i;
const MARKDOWN_HINT_RE =
  /(^|\n)(#{1,4}\s|[-*]\s)|\*\*[^*]+\*\*|\*[^*]+\*|\[[^\]]+\]\([^)]+\)/;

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

function renderInline(raw: string): string {
  const escaped = escapeHtml(raw);
  return escaped
    .replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label: string, url: string) => {
      const unescapedUrl = url.replace(/&amp;/g, "&");
      if (!isSafeMarkdownUrl(unescapedUrl)) return label;
      return `<a href="${escapeHtml(unescapedUrl.trim())}" target="_blank" rel="noopener noreferrer">${label}</a>`;
    })
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
}

export function markdownToHtml(markdown: string): string {
  const lines = markdown.replace(/\r\n?/g, "\n").split("\n");
  const out: string[] = [];
  let listItems: string[] = [];
  let paragraph: string[] = [];

  const flushParagraph = () => {
    if (paragraph.length === 0) return;
    out.push(`<p>${paragraph.map(renderInline).join("<br>")}</p>`);
    paragraph = [];
  };

  const flushList = () => {
    if (listItems.length === 0) return;
    out.push(
      `<ul>${listItems
        .map((item) => {
          if (!item) return "<li><br></li>";
          const hMatch = /^(#{1,4})\s+(.*)$/.exec(item);
          if (hMatch) {
            const level = hMatch[1].length;
            return `<li><h${level}>${renderInline(hMatch[2])}</h${level}></li>`;
          }
          return `<li>${renderInline(item)}</li>`;
        })
        .join("")}</ul>`,
    );
    listItems = [];
  };

  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed) {
      flushParagraph();
      flushList();
      continue;
    }
    const headingMatch = /^(#{1,4})(?:\s+(.*))?$/.exec(trimmed);
    if (headingMatch) {
      flushParagraph();
      flushList();
      const level = headingMatch[1].length;
      const content = headingMatch[2] ?? "";
      out.push(`<h${level}>${content ? renderInline(content) : "<br>"}</h${level}>`);
      continue;
    }
    const listMatch = /^[-*](?:\s+(.*))?$/.exec(trimmed);
    if (listMatch) {
      flushParagraph();
      listItems.push(listMatch[1] ?? "");
      continue;
    }
    flushList();
    paragraph.push(line);
  }

  flushParagraph();
  flushList();
  return out.join("");
}

const BLOCK_TAGS = new Set(["h1", "h2", "h3", "h4", "p", "div", "ul"]);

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

function serializeNode(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) {
    return node.textContent ?? "";
  }
  if (node.nodeType !== Node.ELEMENT_NODE) return "";

  const el = node as HTMLElement;
  const tag = el.tagName.toLowerCase();
  const inner = serializeChildren(el);

  switch (tag) {
    case "h1":
      return `# ${inner.trim()}\n\n`;
    case "h2":
      return `## ${inner.trim()}\n\n`;
    case "h3":
      return `### ${inner.trim()}\n\n`;
    case "h4":
      return `#### ${inner.trim()}\n\n`;
    case "p":
    case "div":
      return inner.trim() ? `${inner.trim()}\n\n` : "";
    case "br":
      return "\n";
    case "strong":
    case "b":
      return inner ? wrapWordsWithMarker(inner, "**") : "";
    case "em":
    case "i":
      return inner ? wrapWordsWithMarker(inner, "*") : "";
    case "a": {
      const href = el.getAttribute("href");
      return isSafeMarkdownUrl(href) ? `[${inner}](${href.trim()})` : inner;
    }
    case "ul": {
      const items = Array.from(el.children)
        .filter((child) => child.tagName.toLowerCase() === "li")
        .map((li) => {
          const text = serializeChildren(li).trim();
          return text ? `- ${text}` : "- ";
        });
      return items.length ? `${items.join("\n")}\n\n` : "";
    }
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
