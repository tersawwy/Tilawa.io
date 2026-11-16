import { Outlet } from "react-router-dom";
import { useJobs } from "../lib/jobs";
import { useGlobalShortcuts } from "../lib/shortcuts";
import { Sidebar } from "./Sidebar";

export function Layout() {
  useGlobalShortcuts();
  const { jobs, loaded } = useJobs();
  return (
    <div className="app">
      <Sidebar jobs={jobs} loaded={loaded} />
      <main className="main"><Outlet /></main>
    </div>
  );
}
