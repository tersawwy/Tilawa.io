import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import "./styles/index.css";
import { Layout } from "./components/Layout";
import { JobsProvider } from "./lib/jobs";
import { NewVideo } from "./screens/NewVideo";
import { SettingsScreen } from "./screens/Settings";
import { FirstRun } from "./screens/FirstRun";
import { JobScreen } from "./screens/JobScreen";
import { Jobs } from "./screens/Jobs";

const router = createBrowserRouter([
  {
    element: <JobsProvider><Layout /></JobsProvider>,
    children: [
      { path: "/", element: <NewVideo /> },
      { path: "/settings", element: <SettingsScreen /> },
      { path: "/jobs", element: <Jobs /> },
      { path: "/job/:id", element: <JobScreen /> },
    ],
  },
  { path: "/setup", element: <FirstRun /> },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode><RouterProvider router={router} /></StrictMode>,
);
