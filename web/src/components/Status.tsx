import type { ReactNode } from "react";
import { Icon, type IconName } from "./Icon";

export type Kind = "ready" | "warn" | "block" | "fail" | "run" | "pass" | "queued";

const STAT: Record<Kind, [IconName, string]> = {
  ready: ["check", "c-ready"], pass: ["check", "c-ready"], warn: ["warn", "c-warn"],
  block: ["ban", "c-block"], fail: ["x", "c-fail"], run: ["clock", "c-run"], queued: ["pending", ""],
};

/** Status is never colour alone: always icon plus word. */
export function Status({ kind, children }: { kind: Kind; children: ReactNode }) {
  const [icon, color] = STAT[kind];
  return (
    <span className={`st ${color}`}>
      <Icon name={icon} />
      <span>{children}</span>
    </span>
  );
}

const PILL_ICON: Record<Exclude<Kind, "pass" | "queued">, IconName> = {
  ready: "check", warn: "warn", block: "ban", fail: "x", run: "clock",
};

export function StatusPill({ kind, children }: { kind: Exclude<Kind, "pass" | "queued">; children: ReactNode }) {
  return (
    <span className={`pill ${kind}`}>
      <Icon name={PILL_ICON[kind]} />
      {children}
    </span>
  );
}
