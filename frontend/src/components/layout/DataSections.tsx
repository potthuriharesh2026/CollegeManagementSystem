import React from "react";
import { DataTable, prettyKey, renderValue } from "@/components/ui/Primitives";

export default function DataSections({
  data,
  search,
  sectionKeys,
  rowFilters,
}: {
  data: Record<string, unknown>;
  search: string;
  sectionKeys?: string[];
  rowFilters?: Record<string, string>;
}) {
  const entries = Object.entries(data).filter(
    ([k]) => k !== "kpis" && k !== "ok" && (!sectionKeys || sectionKeys.includes(k))
  );
  if (!entries.length) {
    return <div className="card text-muted">No records returned for this module view.</div>;
  }

  return (
    <div className="stack" style={{ gap: 16 }}>
      {entries.map(([section, value]) => {
        if (Array.isArray(value)) {
          const filterSrc = rowFilters?.[section];
          const rows = (value as Record<string, unknown>[]).filter((r) => {
            if (!filterSrc || !r || typeof r !== "object") return true;
            try {
              return new RegExp(filterSrc, "i").test(JSON.stringify(r));
            } catch {
              return true;
            }
          });
          if (value.length === 0 || typeof value[0] === "object") {
            return (
              <DataTable
                key={section}
                title={prettyKey(section)}
                rows={rows}
                externalSearch={search}
              />
            );
          }
          return (
            <section key={section} className="card">
              <h2 className="section-title" style={{ marginBottom: 8 }}>{prettyKey(section)}</h2>
              <p style={{ margin: 0 }}>{value.join(", ")}</p>
            </section>
          );
        }

        if (value && typeof value === "object") {
          const kv = Object.entries(value as Record<string, unknown>);
          return (
            <section key={section} className="card">
              <h2 className="section-title" style={{ marginBottom: 12 }}>{prettyKey(section)}</h2>
              <div className="kv-grid">
                {kv.map(([k, v]) => (
                  <div key={k}>
                    <div className="kv-key">{prettyKey(k)}</div>
                    <div className="kv-val">{renderValue(k, v)}</div>
                  </div>
                ))}
              </div>
            </section>
          );
        }

        return (
          <section key={section} className="card row">
            <strong>{prettyKey(section)}</strong>
            <span>{renderValue(section, value)}</span>
          </section>
        );
      })}
    </div>
  );
}
