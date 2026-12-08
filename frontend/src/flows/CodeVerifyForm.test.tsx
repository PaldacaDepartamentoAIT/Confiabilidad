import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { I18nextProvider } from "react-i18next";

import type { ApiResult } from "../api/client";
import { LiveAnnouncer } from "../components/LiveAnnouncer";
import { createI18n } from "../i18n";
import { CodeVerifyForm } from "./CodeVerifyForm";
import { hasCsrfCookie, minutesAndSeconds, type FlowOutcome, type FlowStatus } from "./flowHelpers";

const BASE_STATUS: FlowStatus = {
  code_expires_in: 900,
  resend_in: 0,
  resends_left: 5,
  locked: false,
  expired: false,
};

afterEach(() => {
  vi.useRealTimers();
  document.cookie = "csrftoken=; expires=Thu, 01 Jan 1970 00:00:00 GMT";
});

test("helpers detectan csrftoken y formatean minutos y segundos", () => {
  expect(hasCsrfCookie()).toBe(false);
  document.cookie = "csrftoken=abc";
  expect(hasCsrfCookie()).toBe(true);
  expect(minutesAndSeconds(900)).toBe("15:00");
  expect(minutesAndSeconds(61)).toBe("1:01");
});

test("verifica código válido, bloquea tras quinto error y respeta cuenta atrás 429", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  const i18n = createI18n("es");
  const verifyCode = vi
    .fn<() => Promise<ApiResult<FlowOutcome>>>()
    .mockResolvedValueOnce({ kind: "rateLimited", retryAfter: 3 })
    .mockResolvedValueOnce({ kind: "refused", code: "wrong_code" })
    .mockResolvedValueOnce({ kind: "ok", status: 200, data: { result: "verified" } });
  const fetchStatus = vi
    .fn<() => Promise<ApiResult<FlowStatus>>>()
    .mockResolvedValueOnce({ kind: "ok", status: 200, data: { ...BASE_STATUS, locked: true } });
  const onVerified = vi.fn();
  const onNotFound = vi.fn();

  const { rerender } = render(
    <I18nextProvider i18n={i18n}>
      <LiveAnnouncer>
        <CodeVerifyForm
          publicId="pid-1"
          initiallyLocked={false}
          verifyCode={verifyCode}
          fetchStatus={fetchStatus}
          codeLabel="Código de verificación"
          submitLabel="Verificar"
          lockedNotice="Bloqueado"
          onVerified={onVerified}
          onNotFound={onNotFound}
        />
      </LiveAnnouncer>
    </I18nextProvider>,
  );

  const input = screen.getByLabelText(/^Código de verificación/);
  const submit = screen.getByRole("button", { name: "Verificar" });

  await user.type(input, "123456");
  await user.click(submit);
  expect(await screen.findByText("Demasiados intentos. Vuelve a intentarlo en 3 s.")).toBeVisible();
  expect(submit).toBeDisabled();

  await act(() => vi.advanceTimersByTimeAsync(3000));
  expect(submit).toBeEnabled();

  await user.click(submit);
  expect(await screen.findByText("Bloqueado")).toBeVisible();
  expect(submit).toBeDisabled();

  // Al remontar desbloqueado (p. ej. tras reenvío), acepta el código válido.
  rerender(
    <I18nextProvider i18n={i18n}>
      <LiveAnnouncer>
        <CodeVerifyForm
          key="next"
          publicId="pid-1"
          initiallyLocked={false}
          verifyCode={verifyCode}
          fetchStatus={fetchStatus}
          codeLabel="Código de verificación"
          submitLabel="Verificar"
          lockedNotice="Bloqueado"
          onVerified={onVerified}
          onNotFound={onNotFound}
        />
      </LiveAnnouncer>
    </I18nextProvider>,
  );
  await user.type(screen.getByLabelText(/^Código de verificación/), "123456");
  await user.click(screen.getByRole("button", { name: "Verificar" }));
  await vi.waitFor(() => expect(onVerified).toHaveBeenCalledWith("123456"));
  expect(onNotFound).not.toHaveBeenCalled();
});
