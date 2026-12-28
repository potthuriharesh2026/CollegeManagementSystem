"use client";

import React, { useMemo, useState } from "react";
import { ExternalLink } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  digitalResources: Record<string, unknown>[];
  busy: boolean;
  onOpen: (id: string) => void;
}

export default function DigitalTab({ digitalResources, busy, onOpen }: Props) {
  const [digitalSearch, setDigitalSearch] = useState("");

  const filteredDigital = useMemo(() => {
    const dq = digitalSearch.trim().toLowerCase();
    if (!dq) return digitalResources;
    return digitalResources.filter((d) =>
      [d.title, d.subject, d.type, d.publisher].some((x) => s(x, "").toLowerCase().includes(dq))
    );
  }, [digitalResources, digitalSearch]);

  return (
    <SectionCard
      title="Digital Library & E-Resources"
      subtitle="Institutional licensed e-books, IEEE/journal papers, course packs, and previous question paper archives"
      action={
        <input
          className="input"
          style={{ width: 260 }}
          placeholder="Filter digital title, subject or type..."
          value={digitalSearch}
          onChange={(e) => setDigitalSearch(e.target.value)}
        />
      }
    >
      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(290px, 1fr))", gap: 14 }}>
        {filteredDigital.map((d) => (
          <div key={s(d.id)} className="card" style={{ padding: 16, display: "flex", flexDirection: "column", justifyContent: "space-between", gap: 10 }}>
            <div>
              <div className="row" style={{ justifyContent: "space-between" }}>
                <span className="pill info">{s(d.type)}</span>
                <StatusBadge value={d.access_status} />
              </div>
              <h4 style={{ fontSize: "0.94rem", fontWeight: 700, marginTop: 10 }}>{s(d.title)}</h4>
              <p className="text-muted" style={{ fontSize: "0.8rem", marginTop: 4 }}>
                {s(d.subject)} · {s(d.publisher)}
              </p>
              <p className="text-muted" style={{ fontSize: "0.77rem", marginTop: 4 }}>{s(d.file_format)}</p>
            </div>
            {d.eligible ? (
              <button type="button" className="btn primary sm" disabled={busy} onClick={() => onOpen(s(d.id))}>
                <ExternalLink size={13} /> Access Digital Resource
              </button>
            ) : (
              <span className="text-muted" style={{ fontSize: "0.78rem" }}>Access Restricted</span>
            )}
          </div>
        ))}
      </div>
    </SectionCard>
  );
}
