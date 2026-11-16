import { Icon } from "./Icon";

interface Props { name: string; kind: "done" | "run" | "wait"; pct: number; detail: string; right: string }

export function StageProgress({ name, kind, pct, detail, right }: Props) {
  const icon = kind === "done" ? "check" : kind === "run" ? "clock" : "pending";
  const color = kind === "done" ? "c-ready" : kind === "run" ? "c-run" : "";
  const word = kind === "done" ? "Done" : kind === "run" ? "In progress" : "Waiting";
  return (
    <div className="stg">
      <div className="stg-h">
        <span className={`st ${color}`}><Icon name={icon} /></span>
        <span>{name}</span>
        <span className="r s13 t2">{word}</span>
      </div>
      <div className="pbar" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label={name}>
        <i style={{ width: `${pct}%` }} />
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }} className="s13">
        <span>{detail}</span><span className="mono t2">{right}</span>
      </div>
    </div>
  );
}
