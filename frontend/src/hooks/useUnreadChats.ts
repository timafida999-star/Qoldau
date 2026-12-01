import { useCallback, useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";

import { CHATS_READ_EVENT, fetchUnreadChatsCount } from "@/api/chat";

const POLL_INTERVAL_MS = 20000;

export function useUnreadChatsCount(enabled: boolean): number {
  const { pathname } = useLocation();
  const [count, setCount] = useState(0);
  // A count fetched before a chat was marked read is stale once the read lands.
  const versionRef = useRef(0);

  const refresh = useCallback(async () => {
    const version = ++versionRef.current;
    try {
      const next = await fetchUnreadChatsCount();
      if (version === versionRef.current) setCount(next);
    } catch {
      // Polling failures are retried on the next tick.
    }
  }, []);

  useEffect(() => {
    if (!enabled) {
      versionRef.current += 1;
      setCount(0);
      return;
    }
    refresh();
    const refreshIfVisible = () => {
      if (document.visibilityState === "visible") refresh();
    };
    const timer = setInterval(refreshIfVisible, POLL_INTERVAL_MS);
    window.addEventListener("focus", refreshIfVisible);
    document.addEventListener("visibilitychange", refreshIfVisible);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refreshIfVisible);
      document.removeEventListener("visibilitychange", refreshIfVisible);
    };
  }, [enabled, pathname, refresh]);

  useEffect(() => {
    function handleRead(event: Event) {
      versionRef.current += 1;
      setCount((event as CustomEvent<number>).detail);
    }
    window.addEventListener(CHATS_READ_EVENT, handleRead);
    return () => window.removeEventListener(CHATS_READ_EVENT, handleRead);
  }, []);

  return count;
}
