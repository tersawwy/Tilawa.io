import { useEffect } from "react";
import { useNavigate } from "react-router-dom";

/** App-wide shortcuts: ⌘N new video, ⌘, settings. ⌘↵, Space, ←/→ and Esc are
 *  handled by the screens they belong to. */
export function useGlobalShortcuts() {
  const nav = useNavigate();
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.metaKey) return;
      if (e.key === "n") { e.preventDefault(); nav("/"); }
      else if (e.key === ",") { e.preventDefault(); nav("/settings"); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [nav]);
}
