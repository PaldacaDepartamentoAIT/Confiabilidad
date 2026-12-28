import { parseTableAlignments, splitTableCells, type TableAlign } from "./markdownCodec";

type MdastNode = {
  type: string;
  value?: string;
  align?: TableAlign[];
  children?: MdastNode[];
};

function transformStrikethroughInChildren(children: MdastNode[]): MdastNode[] {
  const result: MdastNode[] = [];
  for (const child of children) {
    if (child.type === "text" && child.value && child.value.includes("~~")) {
      const parts = child.value.split(/(~~[^~\n]+~~)/g);
      for (const part of parts) {
        if (!part) continue;
        if (part.startsWith("~~") && part.endsWith("~~") && part.length > 4) {
          result.push({
            type: "delete",
            children: [{ type: "text", value: part.slice(2, -2) }],
          });
        } else {
          result.push({ type: "text", value: part });
        }
      }
      continue;
    }
    if (child.children && child.type !== "code" && child.type !== "inlineCode") {
      result.push({ ...child, children: transformStrikethroughInChildren(child.children) });
    } else {
      result.push(child);
    }
  }
  return result;
}

function splitPhrasingIntoLines(children: MdastNode[]): MdastNode[][] {
  const lines: MdastNode[][] = [[]];
  for (const child of children) {
    if (child.type === "break") {
      lines.push([]);
      continue;
    }
    if (child.type === "text" && child.value !== undefined) {
      const segments = child.value.split("\n");
      segments.forEach((segment, idx) => {
        if (idx > 0) lines.push([]);
        if (segment) lines[lines.length - 1].push({ type: "text", value: segment });
      });
      continue;
    }
    lines[lines.length - 1].push(child);
  }
  return lines;
}

function plainTextOfLine(line: MdastNode[]): string {
  return line
    .map((node) => {
      if (node.value !== undefined) return node.value;
      if (node.children) return plainTextOfLine(node.children);
      return "";
    })
    .join("");
}

function trimCellNodes(nodes: MdastNode[]): MdastNode[] {
  const out = nodes.map((n) => ({ ...n }));
  while (out.length > 0 && out[0].type === "text") {
    const trimmed = (out[0].value ?? "").replace(/^\s+/, "");
    if (!trimmed) out.shift();
    else {
      out[0] = { ...out[0], value: trimmed };
      break;
    }
  }
  while (out.length > 0 && out[out.length - 1].type === "text") {
    const lastIdx = out.length - 1;
    const trimmed = (out[lastIdx].value ?? "").replace(/\s+$/, "");
    if (!trimmed) out.pop();
    else {
      out[lastIdx] = { ...out[lastIdx], value: trimmed };
      break;
    }
  }
  return out;
}

function splitLineIntoCells(line: MdastNode[], colCount: number): MdastNode[] {
  const buckets: MdastNode[][] = [[]];
  for (const node of line) {
    if (node.type === "text" && node.value !== undefined) {
      let current = "";
      const value = node.value;
      for (let i = 0; i < value.length; i += 1) {
        if (value[i] === "\\" && value[i + 1] === "|") {
          current += "|";
          i += 1;
        } else if (value[i] === "|") {
          if (current) buckets[buckets.length - 1].push({ type: "text", value: current });
          buckets.push([]);
          current = "";
        } else {
          current += value[i];
        }
      }
      if (current) buckets[buckets.length - 1].push({ type: "text", value: current });
    } else {
      buckets[buckets.length - 1].push(node);
    }
  }
  if (buckets.length > 0 && plainTextOfLine(buckets[0]).trim() === "") buckets.shift();
  if (buckets.length > 0 && plainTextOfLine(buckets[buckets.length - 1]).trim() === "")
    buckets.pop();

  const cells: MdastNode[] = [];
  for (let idx = 0; idx < colCount; idx += 1) {
    cells.push({
      type: "tableCell",
      children: trimCellNodes(buckets[idx] ?? []),
    });
  }
  return cells;
}

function expandParagraphTables(paragraph: MdastNode): MdastNode[] {
  const lines = splitPhrasingIntoLines(paragraph.children ?? []);
  const output: MdastNode[] = [];
  let pendingLines: MdastNode[][] = [];

  const flushPending = () => {
    if (pendingLines.length === 0) return;
    const children: MdastNode[] = [];
    pendingLines.forEach((line, idx) => {
      if (idx > 0) children.push({ type: "text", value: "\n" });
      children.push(...line);
    });
    output.push({ type: "paragraph", children });
    pendingLines = [];
  };

  for (let i = 0; i < lines.length; i += 1) {
    const lineText = plainTextOfLine(lines[i]);
    if (lineText.includes("|") && i + 1 < lines.length) {
      const headerCells = splitTableCells(lineText);
      const aligns =
        headerCells.length > 0
          ? parseTableAlignments(plainTextOfLine(lines[i + 1]), headerCells.length)
          : null;
      if (aligns) {
        flushPending();
        const rows: MdastNode[] = [
          { type: "tableRow", children: splitLineIntoCells(lines[i], aligns.length) },
        ];
        let j = i + 2;
        while (j < lines.length) {
          const rowText = plainTextOfLine(lines[j]);
          if (!rowText.trim() || !rowText.includes("|")) break;
          rows.push({
            type: "tableRow",
            children: splitLineIntoCells(lines[j], aligns.length),
          });
          j += 1;
        }
        output.push({
          type: "table",
          align: aligns,
          children: rows,
        });
        i = j - 1;
        continue;
      }
    }
    pendingLines.push(lines[i]);
  }

  flushPending();
  return output;
}

function transformContainer(node: MdastNode): MdastNode {
  if (!node.children) return node;
  const nextChildren: MdastNode[] = [];
  for (const rawChild of node.children) {
    const child =
      rawChild.children && rawChild.type !== "code" && rawChild.type !== "inlineCode"
        ? { ...rawChild, children: transformStrikethroughInChildren(rawChild.children) }
        : rawChild;
    if (child.type === "paragraph") {
      nextChildren.push(...expandParagraphTables(child));
    } else if (child.children && child.type !== "code") {
      nextChildren.push(transformContainer(child));
    } else {
      nextChildren.push(child);
    }
  }
  return { ...node, children: nextChildren };
}

export function remarkGfmLite() {
  return (tree: MdastNode) => {
    const transformed = transformContainer(tree);
    tree.children = transformed.children;
  };
}
