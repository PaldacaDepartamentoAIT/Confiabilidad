import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import { createI18n } from "../i18n";
import { MarkdownEditor } from "./MarkdownEditor";
import { markdownToHtml } from "./markdownCodec";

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

test("switches between rendered mode (M) and raw markdown mode (R) preserving formatting", async () => {
  const user = userEvent.setup();
  render(<Harness initial={"# Planta\n\nTexto **clave**"} />);

  expect(screen.getByRole("heading", { level: 1, name: "Planta" })).toBeVisible();
  await user.click(screen.getByRole("button", { name: "View Markdown code" }));

  const textarea = screen.getByRole("textbox", { name: "Description" }) as HTMLTextAreaElement;
  expect(textarea.tagName).toBe("TEXTAREA");
  expect(textarea.value).toContain("# Planta");
  expect(textarea.value).toContain("**clave**");

  await user.type(textarea, "\n- Bomba A");
  await user.click(screen.getByRole("button", { name: "View rendered text" }));
  expect(screen.getByText("Bomba A").tagName).toBe("LI");
});

test("supports heading dropdown, bold, italic, list, and safe link toolbar actions", async () => {
  const user = userEvent.setup();
  const promptSpy = vi.spyOn(window, "prompt").mockReturnValue("https://example.com");
  render(<Harness />);

  await user.click(screen.getByRole("combobox", { name: "Heading level" }));
  await user.click(screen.getByRole("option", { name: "Heading 2" }));
  expect(screen.getByTestId("md-output").textContent).toContain("## Heading 2");

  await user.click(screen.getByRole("button", { name: "Bold" }));
  expect(screen.getByTestId("md-output").textContent).toContain("**Bold**");

  await user.click(screen.getByRole("button", { name: "Italic" }));
  expect(screen.getByTestId("md-output").textContent).toContain("*Italic*");

  await user.click(screen.getByRole("button", { name: "Bulleted list" }));
  expect(screen.getByTestId("md-output").textContent).toContain("- Bulleted list");

  await user.click(screen.getByRole("button", { name: "Insert link" }));
  expect(screen.getByTestId("md-output").textContent).toContain("[link text](https://example.com)");
  promptSpy.mockRestore();
});

test("sanitizes raw HTML and unsafe links when converting markdown to HTML", () => {
  const html = markdownToHtml("<script>alert(1)</script> [bad](javascript:alert(1))");
  expect(html).not.toContain("<script>");
  expect(html).not.toContain("javascript:");
  expect(html).toContain("bad");
});
