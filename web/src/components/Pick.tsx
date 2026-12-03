"use client";
import { useEffect, useRef, useState } from "react";

// A dropdown in the app's own style. The open list of a native select is
// drawn by the operating system, tall, pale and foreign to the design; this
// is a button and a capped listbox in the app's tokens that does the same
// job: one value, picked from a list.
export default function Pick({ ariaLabel, value, options, onChange }: {
  ariaLabel: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (open) ref.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [open ]);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", onDoc);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      document.removeEventListener("keydown", onKey);
    };
  }, [open ]);

  const current = options.find((o) => o.value === value);

  return (
    <div className="pick" ref={ref}>
      <button type="button" className="pick-btn" aria-label={ariaLabel} aria-haspopup="listbox" aria-expanded={open}
        onClick={() => setOpen((o) => !o)}>
        <span>{current?.label ?? value}</span>
        <span className="pick-chev" aria-hidden="true">▾</span>
      </button>
      {open && (
        <div className="pick-list" role="listbox" aria-label={ariaLabel}>
          {options.map((o) => (
            <button type="button" key={o.value} role="option" aria-selected={o.value === value}
              className="pick-opt" onClick={() => { onChange(o.value); setOpen(false); }}>
              {o.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
