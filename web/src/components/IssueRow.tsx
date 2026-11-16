import type { Issue } from "../lib/qaAdapter";
import { Btn } from "./Btn";
import { Icon } from "./Icon";

interface Props {
  issue: Issue;
  highlighted: boolean;
  onHover: (on: boolean) => void;
  onAction: (issue: Issue) => void;
}

export function IssueRow({ issue, highlighted, onHover, onAction }: Props) {
  const warn = issue.level === "warning";
  return (
    <div className={`is${highlighted ? (warn ? " hl" : " hlb") : ""}`}
      onMouseEnter={() => onHover(true)} onMouseLeave={() => onHover(false)}>
      <span className={warn ? "c-warn" : "c-block"} style={{ paddingTop: 2 }}><Icon name={warn ? "warn" : "ban"} /></span>
      <div className="isb">
        <div className="ist">{issue.title}{issue.when && <> <span className="mono t2" style={{ fontWeight: 400 }}>{issue.when}</span></>}</div>
        <div className="s13 t2">{issue.text}</div>
      </div>
      {issue.action && (
        <Btn kind={`sm${issue.level === "blocking" ? " pri" : ""}`} icon={issue.action.kind === "moment" ? "play" : undefined}
          onClick={() => onAction(issue)}>{issue.action.label}</Btn>
      )}
    </div>
  );
}
