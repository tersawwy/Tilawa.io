import { cloneElement, isValidElement, useId, type ReactElement, type ReactNode } from "react";
import { Icon } from "./Icon";

interface FieldProps {
  label: string;
  children: ReactNode;
  hint?: ReactNode;
  hintKind?: "" | "err" | "ok";
  hintIcon?: "check" | "x" | "info";
}

/** Label + control + hint, wired for assistive tech (htmlFor, aria-describedby). */
export function Field({ label, children, hint, hintKind = "", hintIcon }: FieldProps) {
  const generated = useId();
  const own = isValidElement(children) ? (children.props as { id?: string }).id : undefined;
  const id = own ?? generated;                       // keep an id the control already has
  const hintId = `${id}-hint`;
  const control = isValidElement(children)
    ? cloneElement(children as ReactElement<Record<string, unknown>>, {
        id,
        ...(hint ? { "aria-describedby": hintId } : {}),
      })
    : children;
  return (
    <div className="fl">
      <label className="lbl" htmlFor={id}>{label}</label>
      {control}
      {hint && (
        <div className={`hint ${hintKind}`} id={hintId} role={hintKind === "err" ? "alert" : undefined}>
          {hintIcon && <Icon name={hintIcon} />}
          <span>{hint}</span>
        </div>
      )}
    </div>
  );
}

interface InputProps {
  value: string;
  onChange?: (v: string) => void;
  placeholder?: string;
  mono?: boolean;
  err?: boolean;
  disabled?: boolean;
  label?: string;
  id?: string;
  width?: string;
  type?: string;
  autoComplete?: string;
  [k: string]: unknown;
}

export function Input({ value, onChange, placeholder, mono, err, disabled, label, width, type = "text", ...rest }: InputProps) {
  return (
    <input
      {...rest}
      className={`in${mono ? " m" : ""}${err ? " err" : ""}`}
      type={type}
      value={value}
      placeholder={placeholder}
      disabled={disabled}
      aria-label={label}
      aria-invalid={err || undefined}
      style={width ? { width } : undefined}
      spellCheck={false}
      onChange={(e) => onChange?.(e.target.value)}
    />
  );
}
