"use client";

import { useRouter } from "next/navigation";
import React, { useEffect, useRef, useState } from "react";
import { IconSearch } from "./Icons";

export interface PaletteItem {
  label: string;
  href: string;
  group: string;
  desc: string;
}

export function CommandPalette({
  open,
  onClose,
  items,
}: {
  open: boolean;
  onClose: () => void;
  items: PaletteItem[];
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const q = query.trim().toLowerCase();
  const matches = items.filter(
    (it) => !q || `${it.label} ${it.group} ${it.desc} ${it.href}`.toLowerCase().includes(q)
  );

  return (
    <div className="palette-backdrop" onClick={onClose}>
      <div className="palette-box" onClick={(e) => e.stopPropagation()}>
        <div className="palette-head">
          <IconSearch size={16} />
          <input
            ref={inputRef}
            type="text"
            placeholder="Jump to apps, pages, or routes…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <span className="kbd">Esc</span>
        </div>
        <div className="palette-list">
          {matches.length === 0 ? (
            <div style={{ padding: 20, textAlign: "center", color: "var(--text-muted)", fontSize: 13 }}>
              No matching routes found.
            </div>
          ) : (
            matches.map((it) => (
              <button
                key={it.href}
                className="palette-item"
                onClick={() => {
                  onClose();
                  router.push(it.href);
                }}
              >
                <div>
                  <div style={{ fontWeight: 600, fontSize: 13.5 }}>{it.label}</div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{it.desc}</div>
                </div>
                <span className="route-chip">{it.href}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
