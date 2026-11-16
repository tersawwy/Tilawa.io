import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import type { SetupStatus } from "./types";

/** Dependency and model status. Polls while a model is still downloading. */
export function useSetup() {
  const [setup, setSetup] = useState<SetupStatus | null>(null);
  const refresh = useCallback(() => {
    api.setup().then(setSetup).catch(() => {});
  }, []);
  useEffect(() => {
    refresh();
  }, [refresh]);
  const downloading = setup?.models.some((m) => !m.ready && m.done_bytes > 0) ?? false;
  useEffect(() => {
    if (!downloading) return;
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, [downloading, refresh]);
  return { setup, refresh };
}

/** Why Generate Video can't run yet because of setup, or null when ready. */
export function setupBlocker(setup: SetupStatus | null): string | null {
  if (!setup) return null;
  const missing = setup.deps.filter((d) => !d.ok);
  if (missing.length) return `Finish setup first: ${missing.map((d) => d.label).join(", ")} missing`;
  const left = setup.models.reduce((a, m) => a + (m.ready ? 0 : m.size_bytes - m.done_bytes), 0);
  if (left > 0) return `Waiting for models (${(left / 1e9).toFixed(1)} GB left)`;
  return null;
}
