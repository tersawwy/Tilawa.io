import {
  ArrowsClockwise, CaretDown, CaretRight, CheckCircle, Clock, CircleDashed, Copy,
  DotsThree, DownloadSimple, FileArrowUp, FilmStrip, Folder, Info, Link, Play, Pause,
  Plus, Prohibit, Repeat, SlidersHorizontal, Warning, X, XCircle,
} from "@phosphor-icons/react";
import type { Icon as PhosphorIcon } from "@phosphor-icons/react";

// Same names and roles as the mockups. Phosphor "regular" is the 1.5 px stroke at 24 px.
const MAP = {
  play: Play, pause: Pause, plus: Plus, sliders: SlidersHorizontal,
  check: CheckCircle, x: XCircle, ban: Prohibit, warn: Warning, info: Info,
  repeat: Repeat, download: DownloadSimple, dots: DotsThree, down: CaretDown, right: CaretRight,
  copy: Copy, refresh: ArrowsClockwise, folder: Folder, filearrow: FileArrowUp, link: Link,
  close: X, clock: Clock, pending: CircleDashed, film: FilmStrip,
} satisfies Record<string, PhosphorIcon>;

export type IconName = keyof typeof MAP;
type Size = "ic" | "ic20" | "ic12";

export function Icon({ name, cls = "ic", label }: { name: IconName; cls?: Size; label?: string }) {
  const C = MAP[name];
  const px = cls === "ic20" ? 20 : cls === "ic12" ? 12 : 16;
  return (
    <C
      className={cls}
      size={px}
      weight="regular"
      {...(label ? { role: "img", "aria-label": label } : { "aria-hidden": true })}
    />
  );
}
