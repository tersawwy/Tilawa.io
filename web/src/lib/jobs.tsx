import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Job } from "./types";

interface Ctx { jobs: Job[]; loaded: boolean; refresh: () => void }
const JobsContext = createContext<Ctx>({ jobs: [], loaded: false, refresh: () => {} });
export const useJobs = () => useContext(JobsContext);

const ASKED = "tilawa.notifications.asked";

/** System notification when a run ends. Permission is asked for at the end of the
 *  first run, never on launch. */
async function notifyFinished(title: string, body: string) {
  if (typeof Notification === "undefined") return;
  try {
    if (Notification.permission === "default" && !localStorage.getItem(ASKED)) {
      localStorage.setItem(ASKED, "1");
      await Notification.requestPermission();
    }
    if (Notification.permission === "granted") new Notification(title, { body });
  } catch { /* notifications are optional */ }
}

/** Job history comes from the backend (the output folder); polled gently. Also owns the
 *  tab title and the finished-run notification, since they outlive any one screen. */
export function JobsProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loaded, setLoaded] = useState(false);
  const prevLive = useRef<Map<string, Job>>(new Map());

  const refresh = useCallback(() => {
    api.jobs().then((j) => {
      setJobs(j); setLoaded(true);
      const live = new Map(j.filter((x) => x.status === "run" || x.status === "queued").map((x) => [x.id, x]));
      for (const [id, was] of prevLive.current) {
        if (live.has(id)) continue;
        api.job(id).then((d) => {
          if (d.state === "done") void notifyFinished("Your video is ready", `${was.title} ${was.ref}`.trim());
          else if (d.state === "failed") void notifyFinished("A video didn’t finish", `${was.title} ${was.ref}`.trim());
        }).catch(() => {});
      }
      prevLive.current = live;
    }).catch(() => setLoaded(true));
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, [refresh]);

  // "Rendering 64% · Tilawa"
  useEffect(() => {
    const run = jobs.find((x) => x.status === "run");
    document.title = run ? `${run.text} · Tilawa` : "Tilawa";
  }, [jobs]);

  const value = useMemo(() => ({ jobs, loaded, refresh }), [jobs, loaded, refresh]);
  return <JobsContext.Provider value={value}>{children}</JobsContext.Provider>;
}
