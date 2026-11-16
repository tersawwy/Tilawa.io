import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link } from "react-router-dom";
import { Icon, type IconName } from "./Icon";

interface Props {
  children?: ReactNode;
  kind?: string;              // "pri" | "sm" | "ghost" | "icb" combined with spaces
  icon?: IconName;
  trail?: ReactNode;
  to?: string;
  dis?: boolean;
  aria?: string;
  title?: string;
  onClick?: ButtonHTMLAttributes<HTMLButtonElement>["onClick"];
  type?: "button" | "submit";
}

export function Btn({ children, kind = "", icon, trail, to, dis, aria, title, onClick, type = "button" }: Props) {
  const cls = `btn ${kind}${dis ? " dis" : ""}`.trim();
  const inner = (
    <>
      {icon && <Icon name={icon} />}
      {children != null && <span>{children}</span>}
      {trail}
    </>
  );
  if (to && !dis) {
    return <Link className={cls} to={to} aria-label={aria} title={title}>{inner}</Link>;
  }
  return (
    <button className={cls} type={type} disabled={dis} aria-label={aria} title={title} onClick={onClick}>
      {inner}
    </button>
  );
}

export const Kbd = ({ children }: { children: ReactNode }) => <span className="kbd">{children}</span>;
