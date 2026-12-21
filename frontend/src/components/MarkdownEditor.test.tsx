import { useState } from "react";
import { render, screen } from "@testing-library/react";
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

test("requires selection for text styles, bold, italic, and link and shows bubble hint", async () => {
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
  expect(screen.getByText("Select text first")).toBeVisible();
  expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
});

test("formats selected text with Normal text, headings, bold, italic, and link popover", async () => {
  const user = userEvent.setup();
  render(<Harness initial="Hello world" />);
  await user.click(screen.getByRole("button", { name: "View Markdown code" }));
  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;

  textarea.setSelectionRange(0, 5);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  expect(screen.getByRole("option", { name: "Normal text" })).toBeVisible();
  await user.click(screen.getByRole("option", { name: "Heading 2" }));
  expect(screen.getByTestId("md-output").textContent).toBe("## Hello world");

  // Seleccionar solo el texto después de "## " debe eliminar los "#" previos antes de cambiar el estilo
  const headingTa = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  headingTa.setSelectionRange(3, 8);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 3" }));
  expect(screen.getByTestId("md-output").textContent).toBe("### Hello world");

  const updated = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  updated.setSelectionRange(4, 9);
  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Normal text" }));
  expect(screen.getByTestId("md-output").textContent).toBe("Hello world");

  updated.setSelectionRange(0, 5);
  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toBe("**Hello** world");

  updated.setSelectionRange(0, 9);
  await user.click(screen.getByRole("button", { name: "Insert link" }));
  const linkInput = screen.getByPlaceholderText("Paste a link");
  await user.type(linkInput, "javascript:alert(1)");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByText("Enter a valid http://, https:// or mailto: URL.")).toBeVisible();

  await user.clear(linkInput);
  await user.type(linkInput, "https://example.com");
  await user.click(screen.getByRole("button", { name: "Confirm" }));
  expect(screen.getByTestId("md-output").textContent).toBe("[**Hello**](https://example.com) world");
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
