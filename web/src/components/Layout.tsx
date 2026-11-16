import { useEffect } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useJobs } from "../lib/jobs";
import { useGlobalShortcuts } from "../lib/shortcuts";
import { Sidebar } from "./Sidebar";

export function Layout() {
  useGlobalShortcuts();
  const { jobs, loaded } = useJobs();
  const nav = useNavigate();
  const loc = useLocation();
  // First run: the responsible-use notice must be accepted before anything else.
  useEffect(() => {
    api.setup().then((s) => { if (!s.accepted_notice && loc.pathname !== "/setup") nav("/setup", { replace: true }); }).catch(() => {});
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
    <div className="app">
      <Sidebar jobs={jobs} loaded={loaded} />
      <main className="main"><Outlet /></main>
    </div>
  );
}
