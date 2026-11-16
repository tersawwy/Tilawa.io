import type { ReactNode } from "react";
import { Btn } from "./Btn";

export function TopBar({ children, extra, settings = true }: { children: ReactNode; extra?: ReactNode; settings?: boolean }) {
  return (
    <div className="top">
      {typeof children === "string" ? <h1 className="h1">{children}</h1> : children}
      <div className="top-r">
        {extra}
        {settings && <Btn to="/settings" icon="sliders" title="Settings (⌘,)">Settings</Btn>}
      </div>
    </div>
  );
}
