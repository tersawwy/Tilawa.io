import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import "./styles/index.css";
import { Layout } from "./components/Layout";
import { JobsProvider } from "./lib/jobs";
import { NewVideo } from "./screens/NewVideo";
import { SettingsScreen } from "./screens/Settings";

const router = createBrowserRouter([
  {
    element: <JobsProvider><Layout /></JobsProvider>,
    children: [
      { path: "/", element: <NewVideo /> },
      { path: "/settings", element: <SettingsScreen /> },
    ],
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode><RouterProvider router={router} /></StrictMode>,
);
