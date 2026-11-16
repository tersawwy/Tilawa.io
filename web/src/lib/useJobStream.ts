import { useEffect, useMemo, useState } from "react";
import type { JobEvent } from "./api";
import { reduce } from "./runState";

/** Live events for one job over Server-Sent Events (the server replays from the start). */
export function useJobStream(jobId: string | null, enabled: boolean) {
  const [events, setEvents] = useState<JobEvent[]>([]);
  const [ended, setEnded] = useState(false);
  useEffect(() => {
    setEvents([]); setEnded(false);
    if (!jobId || !enabled) return;
    const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/events`);
    es.onopen = () => setEvents([]);                    // every (re)connect replays from the start
    es.onmessage = (m) => setEvents((prev) => [...prev, JSON.parse(m.data) as JobEvent]);
    es.addEventListener("end", () => { setEnded(true); es.close(); });
    return () => es.close();
  }, [jobId, enabled]);
  const state = useMemo(() => reduce(events), [events]);
  return { state, ended };
}
