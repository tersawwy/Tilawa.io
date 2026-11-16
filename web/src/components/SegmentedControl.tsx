interface Props<T extends string> {
  options: readonly T[];
  value: T;
  onChange: (v: T) => void;
  label: string;
  disabled?: readonly T[];
}

export function SegmentedControl<T extends string>({ options, value, onChange, label, disabled = [] }: Props<T>) {
  return (
    <div className="sgc" role="group" aria-label={label}>
      {options.map((o) => (
        <button
          key={o}
          className={`sgb${o === value ? " on" : ""}`}
          type="button"
          aria-pressed={o === value}
          disabled={disabled.includes(o)}
          onClick={() => onChange(o)}
        >
          {o}
        </button>
      ))}
    </div>
  );
}
