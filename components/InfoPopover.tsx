'use client';

import { CSSProperties, ReactNode, useEffect, useRef, useState } from 'react';

interface Props {
  label: string;            // what the popover explains, for the button title and screen readers
  trigger: ReactNode;
  triggerStyle: CSSProperties;
  children: ReactNode;
}

// A button that opens a short explanation under it. Escape or a click outside closes it.
export default function InfoPopover({ label, trigger, triggerStyle, children }: Props) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    const onDown = (e: PointerEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('pointerdown', onDown);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('pointerdown', onDown);
    };
  }, [open]);

  return (
    <div ref={root} style={{ position: 'relative' }}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        title={label}
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: 6,
          fontFamily: 'inherit',
          whiteSpace: 'nowrap',
          cursor: 'pointer',
          ...triggerStyle,
        }}
      >
        {trigger}
        <span aria-hidden>ⓘ</span>
      </button>

      {open && (
        <div
          role="dialog"
          aria-label={label}
          style={{
            position: 'absolute',
            top: 'calc(100% + 8px)',
            right: 0,
            width: 'min(320px, calc(100vw - 48px))',
            zIndex: 10,
            background: 'var(--bg-card)',
            border: '1px solid var(--border)',
            borderRadius: 8,
            boxShadow: '0 8px 24px rgba(15, 23, 42, 0.14)',
            padding: '12px 14px',
            textAlign: 'left',
            fontSize: 12,
            fontStyle: 'normal',
            lineHeight: 1.7,
            color: 'var(--fg)',
          }}
        >
          {children}
        </div>
      )}
    </div>
  );
}
