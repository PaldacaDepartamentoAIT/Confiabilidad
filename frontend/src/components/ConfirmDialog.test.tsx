import { act, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import { createI18n } from "../i18n";
import { ConfirmDialog } from "./ConfirmDialog";

function renderDialog(props: Partial<Parameters<typeof ConfirmDialog>[0]> = {}) {
  return render(
    <I18nextProvider i18n={createI18n("en")}>
      <ConfirmDialog
        open
        title="Leave without saving?"
        message="You have unsaved changes."
        confirmLabel="Leave"
        cancelLabel="Cancel"
        onConfirm={() => {}}
        onCancel={() => {}}
        {...props}
      />
    </I18nextProvider>,
  );
}

test("closed, renders nothing", () => {
  const { container } = renderDialog({ open: false });

  expect(container).toBeEmptyDOMElement();
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

test("open, renders centered box in portal dialog with accessible title, message and actions", async () => {
  const { container } = renderDialog();

  const dialog = screen.getByRole("dialog", { name: "Leave without saving?" });
  expect(dialog.tagName).toBe("DIALOG");
  expect(dialog).toHaveAttribute("open");
  expect(container).not.toContainElement(dialog);
  expect(document.body).toContainElement(dialog);
  expect(screen.getByText("You have unsaved changes.")).toBeInTheDocument();

  const results = await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } });
  expect(results.violations).toEqual([]);
});

test("calls onConfirm or onCancel via buttons, curtain click, close button, and Escape", async () => {
  const user = userEvent.setup();
  const onConfirm = vi.fn();
  const onCancel = vi.fn();
  renderDialog({ onConfirm, onCancel });

  await user.click(screen.getByRole("button", { name: "Leave" }));
  expect(onConfirm).toHaveBeenCalledTimes(1);

  await user.click(screen.getByRole("button", { name: "Cancel" }));
  await user.click(screen.getByRole("button", { name: "Close" }));
  await user.click(screen.getByRole("dialog"));
  const cancelEvent = new Event("cancel", { cancelable: true });
  fireEvent(screen.getByRole("dialog"), cancelEvent);
  expect(cancelEvent.defaultPrevented).toBe(true);
  expect(onCancel).toHaveBeenCalledTimes(4);
});

test("fades out cleanly before unmounting when open becomes false", () => {
  vi.useFakeTimers();
  try {
    const view = renderDialog({ open: true });
    expect(screen.getByRole("dialog")).not.toHaveClass("is-leaving");

    view.rerender(
      <I18nextProvider i18n={createI18n("en")}>
        <ConfirmDialog
          open={false}
          title="Leave without saving?"
          message="You have unsaved changes."
          confirmLabel="Leave"
          cancelLabel="Cancel"
          onConfirm={() => {}}
          onCancel={() => {}}
        />
      </I18nextProvider>,
    );

    expect(screen.getByRole("dialog")).toHaveClass("is-leaving");
    act(() => {
      vi.advanceTimersByTime(200);
    });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  } finally {
    vi.useRealTimers();
  }
});
