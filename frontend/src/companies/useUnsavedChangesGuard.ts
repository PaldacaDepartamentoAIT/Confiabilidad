import { useCallback, useEffect, useRef, useState } from "react";

import { clearBlockedNavigation, navigate, registerNavigationGuard } from "../routing/router";

export function useUnsavedChangesGuard(dirty: boolean) {
  const allowOnceRef = useRef(false);
  const [pendingTo, setPendingTo] = useState<string | null>(null);

  useEffect(() => {
    if (!dirty) {
      setPendingTo(null);
      return;
    }

    const unregister = registerNavigationGuard((to) => {
      if (allowOnceRef.current) {
        allowOnceRef.current = false;
        return true;
      }
      setPendingTo(to);
      return false;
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
  }, [dirty]);

  const allowNextNavigation = useCallback(() => {
    allowOnceRef.current = true;
  }, []);

  const confirmLeave = useCallback(() => {
    const target = pendingTo;
    setPendingTo(null);
    if (!target) return;
    allowOnceRef.current = true;
    navigate(target);
  }, [pendingTo]);

  const cancelLeave = useCallback(() => {
    clearBlockedNavigation();
    setPendingTo(null);
  }, []);

  return {
    open: pendingTo !== null,
    allowNextNavigation,
    confirmLeave,
    cancelLeave,
  };
}
