import { useEffect, useRef } from "react";

import { registerNavigationGuard } from "../routing/router";

export function useUnsavedChangesGuard(dirty: boolean, message: string): () => void {
  const allowOnceRef = useRef(false);

  useEffect(() => {
    if (!dirty) return;

    const unregister = registerNavigationGuard(() => {
      if (allowOnceRef.current) {
        allowOnceRef.current = false;
        return true;
      }
      return window.confirm(message);
    });

    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      if (allowOnceRef.current) return;
      event.preventDefault();
      event.returnValue = "";
    };

    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      unregister();
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, [dirty, message]);

  return () => {
    allowOnceRef.current = true;
  };
}
