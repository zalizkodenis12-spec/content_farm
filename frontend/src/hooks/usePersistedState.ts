import { useEffect, useRef, useState } from 'react';

const LS_PREFIX = 'mindspace_v3_';
let pendingPatch: Record<string, unknown> = {};
let flushTimer: number | null = null;

function scheduleServerSync(key: string, value: unknown) {
  pendingPatch[key] = value;
  if (flushTimer !== null) {
    window.clearTimeout(flushTimer);
  }
  flushTimer = window.setTimeout(() => {
    const payload = { ...pendingPatch };
    pendingPatch = {};
    flushTimer = null;
    fetch('/api/workspace/state', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ state: payload }),
    }).catch(() => {});
  }, 450);
}

/**
 * Persists UI state instantly in localStorage AND syncs to backend SQLite (/api/workspace/state),
 * so switching tabs, pressing F5, or restarting never loses work!
 */
export function usePersistedState<T>(key: string, initialValue: T): [T, React.Dispatch<React.SetStateAction<T>>] {
  const [value, setValue] = useState<T>(() => {
    try {
      const raw = window.localStorage.getItem(LS_PREFIX + key);
      if (raw !== null) {
        return JSON.parse(raw) as T;
      }
    } catch {
      // ignore parse error
    }
    return initialValue;
  });

  const hydratedRef = useRef(false);
  const userEditedRef = useRef(false);

  // Hydrate from server SQLite if localStorage was empty (never overwrite if user already typed!)
  useEffect(() => {
    if (hydratedRef.current) return;
    hydratedRef.current = true;
    try {
      if (window.localStorage.getItem(LS_PREFIX + key) !== null) return;
    } catch {
      return;
    }
    fetch('/api/workspace/state')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!userEditedRef.current && data?.state && Object.prototype.hasOwnProperty.call(data.state, key)) {
          setValue(data.state[key] as T);
          try {
            window.localStorage.setItem(LS_PREFIX + key, JSON.stringify(data.state[key]));
          } catch {
            // ignore
          }
        }
      })
      .catch(() => {});
  }, [key]);

  const didMountRef = useRef(false);
  useEffect(() => {
    if (!didMountRef.current) {
      didMountRef.current = true;
      return;
    }
    userEditedRef.current = true;
    try {
      window.localStorage.setItem(LS_PREFIX + key, JSON.stringify(value));
    } catch {
      // ignore storage quota
    }
    scheduleServerSync(key, value);
  }, [key, value]);

  return [value, setValue];
}
