import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { I18nextProvider } from "react-i18next";

import { createI18n } from "../i18n";
import { PasswordResetDonePage } from "./PasswordResetDonePage";

afterEach(() => window.history.replaceState(null, "", "/"));

test.each([
  ["es", "Contraseña restablecida", "Iniciar sesión"],
  ["pt-BR", "Senha redefinida", "Iniciar sessão"],
  ["en", "Password reset", "Sign in"],
])("renders confirmation in %s, navigates to /login and passes axe", async (lang, title, link) => {
  window.history.replaceState(null, "", "/password-reset/done");
  const user = userEvent.setup();
  render(
    <I18nextProvider i18n={createI18n(lang)}>
      <PasswordResetDonePage />
    </I18nextProvider>,
  );

  expect(screen.getByRole("heading", { level: 1, name: title })).toBeVisible();
  expect(document.body.textContent).not.toMatch(/@/);
  const signIn = screen.getByRole("link", { name: link });
  expect(signIn).toHaveAttribute("href", "/login");
  expect(
    await axe.run(document.body, { rules: { "color-contrast": { enabled: false } } }),
  ).toMatchObject({ violations: [] });

  await user.click(signIn);
  expect(window.location.pathname).toBe("/login");
});
