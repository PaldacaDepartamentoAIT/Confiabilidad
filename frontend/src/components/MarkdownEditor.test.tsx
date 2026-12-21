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
      <MarkdownEditor id="desc" value={value} onChange={setValue} placeholder="Write here" />
      <output data-testid="md-output">{value}</output>
    </I18nextProvider>
  );
}

test("switches between rendered mode (M) and raw markdown mode (R) preserving bullets", async () => {
  const user = userEvent.setup();
  render(<Harness initial={"# Planta\n\nTexto **clave**"} />);

  expect(screen.getByRole("heading", { level: 1, name: "Planta" })).toBeVisible();
  await user.click(screen.getByRole("button", { name: "View Markdown code" }));

  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  expect(textarea.tagName).toBe("TEXTAREA");
  expect(textarea.value).toContain("# Planta");
  expect(textarea.value).toContain("**clave**");

  await user.type(textarea, "\n- Bomba A\n- ");
  await user.click(screen.getByRole("button", { name: "View rendered text" }));
  expect(screen.getByText("Bomba A").tagName).toBe("LI");
  expect(screen.getAllByRole("listitem")).toHaveLength(2);

  await user.click(screen.getByRole("button", { name: "View Markdown code" }));
  const roundTrip = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  expect(roundTrip.value).toContain("- Bomba A");
  expect(roundTrip.value).toContain("- ");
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
  await user.click(screen.getByRole("button", { name: "View Markdown code" }));
  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;

  // Cursor colapsado en la línea (sin selección) cambia toda la línea y actualiza el botón a H2
  textarea.setSelectionRange(2, 2);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 2" }));
  expect(screen.getByTestId("md-output").textContent).toBe("## Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H2");

  // Seleccionar solo una palabra dentro de "## Hello world" borra los '#' previos antes de aplicar H3
  const headingTa = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  headingTa.setSelectionRange(3, 8);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 3" }));
  expect(screen.getByTestId("md-output").textContent).toBe("### Hello world");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("H3");

  // Salto de línea en un título mantiene el tipo de texto en la siguiente línea
  const h3Ta = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  h3Ta.focus();
  h3Ta.setSelectionRange(h3Ta.value.length, h3Ta.value.length);
  await user.keyboard("{Enter}");
  expect(screen.getByTestId("md-output").textContent).toBe("### Hello world\n### ");

  // Volver a texto normal solo borra las '#' de la línea actual y regresa el botón a Tt
  const line2Ta = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  line2Ta.setSelectionRange(0, 0);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Normal text" }));
  expect(screen.getByTestId("md-output").textContent).toBe("Hello world\n### ");
  expect(screen.getByRole("combobox", { name: "Heading level" })).toHaveTextContent("Tt");

  // Indicador activo de negrita y cursiva según posición del cursor
  const boldTa = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  boldTa.setSelectionRange(0, 5);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**Hello** world\n### ");
  const afterBold = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  afterBold.setSelectionRange(3, 3);
  fireEvent.select(afterBold);
  expect(screen.getByRole("button", { name: "Bold" })).toHaveAttribute("aria-pressed", "true");
  expect(screen.getByRole("button", { name: "Italic" })).toHaveAttribute("aria-pressed", "false");
});

test("validates and inserts links via the popover above the link button", async () => {
  const user = userEvent.setup();
  render(<Harness initial="Hello world" />);
  await user.click(screen.getByRole("button", { name: "View Markdown code" }));
  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;

  textarea.setSelectionRange(0, 5);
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

test("bullet list button inserts only the bullet without label text", async () => {
  const user = userEvent.setup();
  render(<Harness />);

  await user.click(screen.getByRole("button", { name: "Bulleted list" }));
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
  expect(screen.getByTestId("md-output").textContent).not.toContain("Bulleted list");
  expect(screen.getByTestId("md-output").textContent).toBe("-");
});

test("sanitizes raw HTML and unsafe links when converting markdown to HTML", () => {
  const html = markdownToHtml("<script>alert(1)</script> [bad](javascript:alert(1))");
  expect(html).not.toContain("<script>");
  expect(html).not.toContain("javascript:");
  expect(html).toContain("bad");

  const div = document.createElement("div");
  div.innerHTML = "<ul><li><br></li></ul>";
  expect(htmlToMarkdown(div)).toBe("-");
});
