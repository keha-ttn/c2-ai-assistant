import { useCallback, useEffect, useState } from "react";

import { DEFAULT_USER_ID } from "../api/client";
import { listAssistantSessions } from "../api/assistant";

function storageKey(userId: number): string {
  return `support-assistant-session-user-${userId}`;
}

export function readStoredSessionId(userId: number): string | null {
  return localStorage.getItem(storageKey(userId));
}

export function writeStoredSessionId(userId: number, sessionId: string | null) {
  const key = storageKey(userId);
  if (sessionId) {
    localStorage.setItem(key, sessionId);
  } else {
    localStorage.removeItem(key);
  }
}

/**
 * Active session id: persisted per demo user in localStorage (all tabs)
 * and restored from the database when missing.
 */
export function useAssistantSession() {
  const userId = DEFAULT_USER_ID;
  const [sessionId, setSessionIdState] = useState<string | null>(() =>
    readStoredSessionId(userId),
  );
  const [resolving, setResolving] = useState(!readStoredSessionId(userId));

  const setSessionId = useCallback(
    (id: string | null) => {
      writeStoredSessionId(userId, id);
      setSessionIdState(id);
    },
    [userId],
  );

  useEffect(() => {
    let cancelled = false;

    async function resolve() {
      const stored = readStoredSessionId(userId);
      if (stored) {
        setSessionIdState(stored);
        setResolving(false);
        return;
      }
      try {
        const { sessions } = await listAssistantSessions();
        if (cancelled) {
          return;
        }
        const latest = sessions[0]?.session_id ?? null;
        if (latest) {
          writeStoredSessionId(userId, latest);
          setSessionIdState(latest);
        }
      } finally {
        if (!cancelled) {
          setResolving(false);
        }
      }
    }

    void resolve();
    return () => {
      cancelled = true;
    };
  }, [userId]);

  useEffect(() => {
    const key = storageKey(userId);
    const onStorage = (event: StorageEvent) => {
      if (event.key !== key) {
        return;
      }
      setSessionIdState(event.newValue);
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, [userId]);

  return { sessionId, setSessionId, resolving, userId };
}