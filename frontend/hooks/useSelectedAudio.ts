"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useSyncExternalStore } from "react";

const KEY = "freewave:last-audio";
const ID_RE = /^[a-f0-9]{32}$/;

// localStorage as a tiny external store, so every lab sees the same "last recording".
const listeners = new Set<() => void>();
function subscribe(listener: () => void) {
  listeners.add(listener);
  window.addEventListener("storage", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", listener);
  };
}
function readStored(): string | null {
  const stored = window.localStorage.getItem(KEY);
  return stored && ID_RE.test(stored) ? stored : null;
}
function writeStored(id: string | null) {
  if (id) window.localStorage.setItem(KEY, id);
  else window.localStorage.removeItem(KEY);
  listeners.forEach((l) => l());
}

/** The recording every lab works on: `?id=` in the URL wins, else the last one opened. */
export function useSelectedAudio(): [string | null, (id: string | null) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const fromUrl = params.get("id");
  // The server has no localStorage, so it renders "no remembered recording".
  const remembered = useSyncExternalStore(subscribe, readStored, () => null);

  useEffect(() => {
    if (fromUrl && ID_RE.test(fromUrl) && readStored() !== fromUrl) writeStored(fromUrl);
  }, [fromUrl]);

  const select = useCallback(
    (id: string | null) => {
      writeStored(id);
      router.replace(id ? `${pathname}?id=${id}` : pathname, { scroll: false });
    },
    [pathname, router],
  );

  const id = fromUrl && ID_RE.test(fromUrl) ? fromUrl : remembered;
  return [id, select];
}

export function forgetAudio(id: string) {
  if (readStored() === id) writeStored(null);
}
