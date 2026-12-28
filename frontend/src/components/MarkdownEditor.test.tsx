import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import { createI18n } from "../i18n";
import { MarkdownEditor } from "./MarkdownEditor";
import { htmlToMarkdown, markdownToHtml } from "./markdownCodec";

function Harness({ initial = "" }: { initial?: string }) {
  const [value, setValue] = useState(initial);
  return (
    <I18nextProvider i18n={createI18n("en")}>
      <label htmlFor="desc">Description</label>
      <MarkdownEditor
        id="desc"
        ariaLabel="Description"
        value={value}
        onChange={setValue}
        placeholder="Write here"
      />
      <output data-testid="md-output">{value}</output>
    </I18nextProvider>
  );
}

function selectNodeRange(node: Node, start: number, end: number) {
  const range = document.createRange();
  range.setStart(node, start);
  range.setEnd(node, end);
  const sel = window.getSelection()!;
  sel.removeAllRanges();
  sel.addRange(range);
}

test("switches between rendered mode (M) and read-only markdown mode (R) preserving bullets", async () => {
  const user = userEvent.setup();
  render(<Harness initial={"# Planta\n\nTexto **clave**\n\n- Bomba A\n- "} />);

  expect(screen.getByRole("heading", { level: 1, name: "Planta" })).toBeVisible();
  const switchToMd = screen.getByRole("button", { name: "View Markdown code" });
  expect(switchToMd).toHaveTextContent("M");
  await user.click(switchToMd);

  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  expect(textarea.tagName).toBe("TEXTAREA");
  expect(textarea).toHaveAttribute("readonly");
  expect(textarea.value).toContain("# Planta");
  expect(textarea.value).toContain("**clave**");
  expect(textarea.value).toContain("- Bomba A");
  expect(textarea.value).toContain("- ");

  // En modo Markdown (solo lectura), los botones de edición desaparecen y solo queda Copiar (y R)
  expect(screen.queryByRole("combobox", { name: "Heading level" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Bold" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Italic" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Bulleted list" })).not.toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Insert link" })).not.toBeInTheDocument();

  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    configurable: true,
    value: { writeText },
  });
  await user.click(screen.getByRole("button", { name: "Copy Markdown" }));
  expect(writeText).toHaveBeenCalledWith(textarea.value);
  const copiedBtn = screen.getByRole("button", { name: "Copied" });
  expect(copiedBtn).toBeVisible();
  expect(copiedBtn.textContent).toBe("");

  const before = textarea.value;
  await user.type(textarea, "extra");
  expect(textarea.value).toBe(before);

  const switchToRendered = screen.getByRole("button", { name: "View rendered text" });
  expect(switchToRendered).toHaveTextContent("R");
  await user.click(switchToRendered);
  expect(screen.getByText("Bomba A").tagName).toBe("LI");
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});

test("requires selection for bold, italic, and link with bubble hint, but not for text style", async () => {
  const user = userEvent.setup();
  render(<Harness initial="Hello" />);

  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByText("Select text first")).toBeVisible();
  expect(screen.getByTestId("md-output").textContent).toBe("Hello");

  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByText("Select text first")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "Insert link" }));
  expect(screen.getByText("Select text first")).toBeVisible();

  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  expect(screen.getByRole("listbox")).toBeVisible();
});

test("updates line style without selection, strips prior '#', carries heading on Enter, and updates active buttons", async () => {
  const user = userEvent.setup();
  render(<Harness initial="Hello world" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  selectNodeRange(editor.querySelector("p")!.firstChild!, 2, 2);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 1" }));
  expect(screen.getByTestId("md-output").textContent).toBe("# Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H1");

  selectNodeRange(editor.querySelector("h1")!.firstChild!, 2, 2);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 2" }));
  expect(screen.getByTestId("md-output").textContent).toBe("## Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H2");

  // Cambiar a H3 y H4 reemplaza el encabezado sin duplicar '#'
  selectNodeRange(editor.querySelector("h2")!.firstChild!, 1, 5);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 3" }));
  expect(screen.getByTestId("md-output").textContent).toBe("### Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H3");

  selectNodeRange(editor.querySelector("h3")!.firstChild!, 1, 5);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 4" }));
  expect(screen.getByTestId("md-output").textContent).toBe("#### Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H4");

  selectNodeRange(editor.querySelector("h4")!.firstChild!, 1, 5);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 3" }));

  // Salto de línea dentro de un título conserva el mismo tipo en la nueva línea
  const h3Text = editor.querySelector("h3")!.firstChild!;
  selectNodeRange(h3Text, h3Text.textContent!.length, h3Text.textContent!.length);
  fireEvent.keyDown(editor, { key: "Enter" });
  expect(editor.querySelectorAll("h3")).toHaveLength(2);

  // Volver a texto normal limpia el encabezado y regresa el botón a Tt
  selectNodeRange(editor.querySelector("h3")!.firstChild!, 0, 0);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Normal text" }));
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("Tt");
  expect(screen.getByTestId("md-output").textContent).toBe("Hello world\n\n### ");
});

test("validates and inserts links via the popover above the link button", async () => {
  const user = userEvent.setup();
  render(<Harness initial="Hello world" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  selectNodeRange(editor.querySelector("p")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Insert link" }));
  const linkInput = screen.getByPlaceholderText("Paste a link");
  await user.type(linkInput, "javascript:alert(1)");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByText("Enter a valid http://, https:// or mailto: URL.")).toBeVisible();

  await user.clear(linkInput);
  await user.type(linkInput, "https://example.com");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByTestId("md-output").textContent).toBe("[Hello](https://example.com) world");
});

test("sanitizes raw HTML and unsafe links when converting markdown to HTML", () => {
  const html = markdownToHtml("<script>alert(1)</script> [bad](javascript:alert(1))");
  expect(html).not.toContain("<script>");
  expect(html).not.toContain("javascript:");
  expect(html).toContain("bad");

  const div = document.createElement("div");
  div.innerHTML = "<ul><li><br></li></ul>";
  expect(htmlToMarkdown(div)).toBe("- ");
});

test("preserves empty heading prefix and trailing space across R and M mode toggles", async () => {
  const user = userEvent.setup();
  render(<Harness initial="# " />);

  const editor = screen.getByRole("textbox", { name: "Description" });
  expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
  expect(editor.textContent).not.toContain("#");

  await user.click(screen.getByRole("button", { name: "View Markdown code" }));
  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  expect(textarea.value).toBe("# ");

  const switchToRendered = screen.getByRole("button", { name: "View rendered text" });
  expect(switchToRendered).toHaveTextContent("R");
  await user.click(switchToRendered);
  const rerendered = screen.getByRole("textbox", { name: "Description" });
  expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
  expect(rerendered.textContent).not.toContain("#");
  expect(screen.getByTestId("md-output").textContent).toBe("# ");
});

test("clears bold and italic state when toggled off in rendered mode", async () => {
  const user = userEvent.setup();
  render(<Harness initial="**Hello** *world*" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  selectNodeRange(editor.querySelector("strong")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(editor.querySelector("strong")).toBeNull();

  selectNodeRange(editor.querySelector("em")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(editor.querySelector("em")).toBeNull();
  expect(screen.getByTestId("md-output").textContent).toBe("Hello world");
});

test("renders markdown syntax live as text is modified in rendered mode", () => {
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;

  editor.innerHTML = "<p>## Titulo</p>";
  selectNodeRange(editor.querySelector("p")!.firstChild!, 3, 3);
  fireEvent.input(editor);

  expect(editor.querySelector("h2")).toHaveTextContent("Titulo");
  expect(screen.getByTestId("md-output").textContent).toBe("## Titulo");

  editor.innerHTML = "<p>**clave**</p>";
  selectNodeRange(editor.querySelector("p")!.firstChild!, 9, 9);
  fireEvent.input(editor);

  expect(editor.querySelector("strong")).toHaveTextContent("clave");
  expect(screen.getByTestId("md-output").textContent).toBe("**clave**");
});

test("bold and italic overwrite each other and override headings in rendered mode", async () => {
  const user = userEvent.setup();
  render(<Harness initial="## Hello" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  // B sobre un título lo convierte a texto normal en negrita
  selectNodeRange(editor.querySelector("h2")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**Hello**");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("Tt");
  expect(screen.getByRole("button", { name: "Bold" })).toHaveAttribute("aria-pressed", "true");

  // I sobre negrita la reemplaza por cursiva
  selectNodeRange(editor.querySelector("strong")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("*Hello*");
  expect(screen.getByRole("button", { name: "Bold" })).toHaveAttribute("aria-pressed", "false");
  expect(screen.getByRole("button", { name: "Italic" })).toHaveAttribute("aria-pressed", "true");

  // Enlace sobre cursiva la reemplaza por enlace
  selectNodeRange(editor.querySelector("em")!.firstChild!, 0, 5);
  await user.click(screen.getByRole("button", { name: "Insert link" }));
  await user.type(screen.getByPlaceholderText("Paste a link"), "https://example.com");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByTestId("md-output").textContent).toBe("[Hello](https://example.com)");
});

test("supports Ctrl+Z and Ctrl+Y history for words added, words deleted, and formatting changes", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;

  // Añadir palabra 1 (finaliza con espacio)
  editor.innerHTML = "<p>hola </p>";
  fireEvent.input(editor);
  // Añadir palabra 2 (finaliza con espacio)
  editor.innerHTML = "<p>hola mundo </p>";
  fireEvent.input(editor);
  // Cambio de formato: pasar a H2
  selectNodeRange(editor.querySelector("p")!.firstChild!, 0, 0);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 2" }));
  expect(screen.getByTestId("md-output").textContent).toBe("## hola mundo");

  // Ctrl+Z deshace el cambio de estilo
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola mundo");
  // Ctrl+Z deshace la palabra 2
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola");
  // Ctrl+Z deshace la palabra 1
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("");

  // Ctrl+Y rehace paso a paso
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola mundo");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("## hola mundo");

  // Eliminar una palabra registra el estado previo y el nuevo en el historial
  editor.innerHTML = "<h2>hola</h2>";
  fireEvent.input(editor);
  expect(screen.getByTestId("md-output").textContent).toBe("## hola");
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("## hola mundo");
});

test("tracks initial empty state and bold, italic, and link states without clearing redo stack on undo", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;

  editor.innerHTML = "<p>hola</p>";
  fireEvent.input(editor);

  // Bold
  selectNodeRange(editor.querySelector("p")!.firstChild!, 0, 4);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**hola**");

  // Italic
  selectNodeRange(editor.querySelector("strong")!.firstChild!, 0, 4);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("*hola*");

  // Link
  selectNodeRange(editor.querySelector("em")!.firstChild!, 0, 4);
  await user.click(screen.getByRole("button", { name: "Insert link" }));
  await user.type(screen.getByPlaceholderText("Paste a link"), "https://example.com");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByTestId("md-output").textContent).toBe("[hola](https://example.com)");

  // Ctrl+Z hasta el estado cero (vacío) pasando por cada formato
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("*hola*");
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("**hola**");
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola");
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("");

  // Ctrl+Y recupera todos los estados sin haberse borrado
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("hola");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("**hola**");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("*hola*");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("[hola](https://example.com)");

  // Volver atrás y modificar sí borra el historial hacia adelante
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("*hola*");
  selectNodeRange(editor.querySelector("em")!.firstChild!, 0, 4);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**hola**");
  fireEvent.keyDown(editor, { key: "y", ctrlKey: true });
  expect(screen.getByTestId("md-output").textContent).toBe("**hola**");
});

test("wraps each word individually for bold and italic markdown output", async () => {
  const user = userEvent.setup();
  render(<Harness initial="una uva" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  selectNodeRange(editor.querySelector("p")!.firstChild!, 0, 7);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("*una* *uva*");

  selectNodeRange(editor.querySelector("em")!.firstChild!, 0, 7);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**una** **uva**");

  const div = document.createElement("div");
  div.innerHTML = "<p><em> una   uva </em></p>";
  expect(htmlToMarkdown(div)).toBe("*una*   *uva*");
});

test("expands partial word selections to full words for bold, italic, and link", async () => {
  const user = userEvent.setup();
  render(<Harness initial="una uva dulce" />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  // Subrayar solo "na" dentro de "una" aplica bold a toda la palabra "una"
  selectNodeRange(editor.querySelector("p")!.firstChild!, 1, 3);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**una** uva dulce");

  // Subrayar "va du" entre dos palabras aplica italic a ambas palabras completas
  const tailText = editor.querySelector("p")!.lastChild!;
  selectNodeRange(tailText, 2, 7);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**una** *uva* *dulce*");

  // Subrayar parcialmente dentro de la nueva escena aplica enlace a la palabra completa
  editor.innerHTML = "<p>planta norte</p>";
  fireEvent.input(editor);
  selectNodeRange(editor.querySelector("p")!.firstChild!, 2, 5);
  await user.click(screen.getByRole("button", { name: "Insert link" }));
  await user.type(screen.getByPlaceholderText("Paste a link"), "https://example.com");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByTestId("md-output").textContent).toBe("[planta](https://example.com) norte");
});

test("toggles or switches only the word under the cursor without selection inside a multi-word bold/italic span", async () => {
  const user = userEvent.setup();
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;

  // Caso real: el usuario escribió toda la frase dentro del mismo <strong>
  editor.innerHTML = "<p><strong>una uva dulce</strong></p>";
  fireEvent.input(editor);
  const textNode = editor.querySelector("strong")!.firstChild!;

  // Cursor colapsado dentro de "uva" (sin subrayar) -> cambia solo "uva" a cursiva
  selectNodeRange(textNode, 5, 5);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**una** *uva* **dulce**");

  // Cursor colapsado dentro de "uva" (en cursiva) -> vuelve a quitar cursiva solo en "uva"
  const emText = editor.querySelector("em")!.firstChild!;
  selectNodeRange(emText, 1, 1);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**una** uva **dulce**");
});

test("formats words across multiple list items without breaking the list structure", async () => {
  const user = userEvent.setup();
  render(<Harness initial={"- adas ad\n- a"} />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  const items = editor.querySelectorAll("li");
  const range = document.createRange();
  range.setStart(items[0].firstChild!, 5);
  range.setEnd(items[1].firstChild!, 1);
  const sel = window.getSelection()!;
  sel.removeAllRanges();
  sel.addRange(range);

  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(editor.querySelectorAll("li")).toHaveLength(2);
  expect(screen.getByTestId("md-output").textContent).toBe("- adas *ad*\n- *a*");

  // Volver a subrayar ambos ítems en cursiva y pulsar Italic limpia el estado a texto normal
  const ems = editor.querySelectorAll("em");
  const clearRange = document.createRange();
  clearRange.setStart(ems[0].firstChild!, 0);
  clearRange.setEnd(ems[1].firstChild!, 1);
  sel.removeAllRanges();
  sel.addRange(clearRange);
  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(editor.querySelectorAll("em")).toHaveLength(0);
  expect(editor.querySelectorAll("li")).toHaveLength(2);
  expect(screen.getByTestId("md-output").textContent).toBe("- adas ad\n- a");
});

test("removes the bullet when pressing Backspace at the start of a list item", () => {
  render(<Harness initial={"- uno\n- dos\n- tres"} />);
  const editor = screen.getByRole("textbox", { name: "Description" });

  // Backspace al inicio del ítem del medio lo convierte en párrafo manteniendo las demás viñetas
  const items = editor.querySelectorAll("li");
  selectNodeRange(items[1].firstChild!, 0, 0);
  fireEvent.keyDown(editor, { key: "Backspace" });

  expect(editor.querySelectorAll("li")).toHaveLength(2);
  expect(editor.querySelector("p")).toHaveTextContent("dos");
  expect(screen.getByTestId("md-output").textContent).toBe("- uno\n\ndos\n\n- tres");

  // Ctrl+Z restaura el punto de la lista
  fireEvent.keyDown(editor, { key: "z", ctrlKey: true });
  expect(editor.querySelectorAll("li")).toHaveLength(3);
  expect(screen.getByTestId("md-output").textContent).toBe("- uno\n- dos\n- tres");
});

test("renders pasted GFM tables, horizontal rules, ordered lists, blockquotes, code, and strikethrough and round-trips", () => {
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;

  const sample = [
    "---",
    "",
    "### 3. Funcionalidades Principales",
    "",
    "| Módulo | Descripción |",
    "| :-- | :-- |",
    "| **Panel de Monitoreo** | Seguimiento en vivo con `alertas` y ~~ruido~~. |",
    "",
    "1. Primero",
    "2. Segundo",
    "",
    "> Nota _importante_ de __operación__ con mi_variable",
    "",
    "```ts",
    "const #notHeading = 1;",
    "```",
  ].join("\n");

  fireEvent.paste(editor, {
    clipboardData: {
      getData: () => sample,
    },
  });

  expect(editor.querySelector("hr")).toBeInTheDocument();
  expect(editor.querySelector("h3")).toHaveTextContent("3. Funcionalidades Principales");
  const table = editor.querySelector("table")!;
  expect(table).toBeInTheDocument();
  expect(table.querySelectorAll("th").length).toBe(2);
  expect(table.querySelector("td strong")).toHaveTextContent("Panel de Monitoreo");
  expect(table.querySelector("td code")).toHaveTextContent("alertas");
  expect(table.querySelector("td del")).toHaveTextContent("ruido");
  expect(editor.querySelectorAll("ol > li")).toHaveLength(2);
  expect(editor.querySelector("blockquote em")).toHaveTextContent("importante");
  expect(editor.querySelector("blockquote strong")).toHaveTextContent("operación");
  expect(editor.querySelector("blockquote")).toHaveTextContent("mi_variable");
  expect(editor.querySelector("pre code")).toHaveTextContent("const #notHeading = 1;");

  const output = screen.getByTestId("md-output").textContent ?? "";
  expect(output).toContain("---");
  expect(output).toContain("| Módulo | Descripción |");
  expect(output).toContain("| :--- | :--- |");
  expect(output).toContain(
    "| **Panel** **de** **Monitoreo** | Seguimiento en vivo con `alertas` y ~~ruido~~. |",
  );
  expect(output).toContain("1. Primero\n2. Segundo");
  expect(output).toContain("> Nota *importante* de **operación** con mi_variable");
  expect(output).toContain("```\nconst #notHeading = 1;\n```");
});

test("converts typed '- ', '* ', and '1. ' into live lists without a list toolbar button", () => {
  render(<Harness />);
  const editor = screen.getByRole("textbox", { name: "Description" }) as HTMLDivElement;
  expect(screen.queryByRole("button", { name: "Bulleted list" })).not.toBeInTheDocument();

  editor.innerHTML = "<p>- Bomba</p>";
  selectNodeRange(editor.querySelector("p")!.firstChild!, 2, 2);
  fireEvent.input(editor);
  expect(editor.querySelector("ul > li")).toHaveTextContent("Bomba");
  expect(screen.getByTestId("md-output").textContent).toBe("- Bomba");

  editor.innerHTML = "<p>* Válvula</p>";
  selectNodeRange(editor.querySelector("p")!.firstChild!, 2, 2);
  fireEvent.input(editor);
  expect(editor.querySelector("ul > li")).toHaveTextContent("Válvula");
  expect(screen.getByTestId("md-output").textContent).toBe("- Válvula");

  editor.innerHTML = "<p>1. Inspección</p>";
  selectNodeRange(editor.querySelector("p")!.firstChild!, 3, 3);
  fireEvent.input(editor);
  expect(editor.querySelector("ol > li")).toHaveTextContent("Inspección");
  expect(screen.getByTestId("md-output").textContent).toBe("1. Inspección");
});
