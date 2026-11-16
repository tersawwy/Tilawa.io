import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Job } from "./types";

interface Ctx { jobs: Job[]; loaded: boolean; refresh: () => void }
const JobsContext = createContext<Ctx>({ jobs: [], loaded: false, refresh: () => {} });
export const useJobs = () => useContext(JobsContext);

/** Job history comes from the backend (the output folder); polled gently. */
export function JobsProvider({ children }: { children: ReactNode }) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loaded, setLoaded] = useState(false);
  const refresh = useCallback(() => {
    api.jobs().then((j) => { setJobs(j); setLoaded(true); }).catch(() => setLoaded(true));
  }, []);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 4000);
    return () => clearInterval(t);
  }, [refresh]);
  const value = useMemo(() => ({ jobs, loaded, refresh }), [jobs, loaded, refresh]);
  return <JobsContext.Provider value={value}>{children}</JobsContext.Provider>;
}
