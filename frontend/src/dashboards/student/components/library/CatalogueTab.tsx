"use client";

import React, { useMemo, useState } from "react";
import { BookMarked, ChevronLeft, ChevronRight, ExternalLink, Info, Search } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  catalogue: Record<string, unknown>[];
  onDetails: (book: Record<string, unknown>) => void;
  onReserve: (book: Record<string, unknown>) => void;
  onDigital: (id: string) => void;
}

export default function CatalogueTab({ catalogue, onDetails, onReserve, onDigital }: Props) {
  const [q, setQ] = useState("");
  const [catFilter, setCatFilter] = useState("All");
  const [availFilter, setAvailFilter] = useState("All");
  const [fmtFilter, setFmtFilter] = useState("All");
  const [yearFilter, setYearFilter] = useState("All");
  const [sortBy, setSortBy] = useState<"title" | "author" | "year" | "available">("title");
  const [page, setPage] = useState(1);
  const pageSize = 6;

  const categories = useMemo(
    () => ["All", ...Array.from(new Set(catalogue.map((b) => s(b.category, "General"))))],
    [catalogue]
  );
  const years = useMemo(
    () => ["All", ...Array.from(new Set(catalogue.map((b) => s(b.year, "")).filter(Boolean))).sort((a, b) => b.localeCompare(a))],
    [catalogue]
  );

  const filteredCatalogue = useMemo(() => {
    const query = q.trim().toLowerCase();
    const list = catalogue.filter((b) => {
      if (catFilter !== "All" && s(b.category) !== catFilter) return false;
      if (fmtFilter !== "All" && !s(b.format).toLowerCase().includes(fmtFilter.toLowerCase())) return false;
      if (yearFilter !== "All" && s(b.year) !== yearFilter) return false;
      if (availFilter === "Available" && Number(b.available_copies || 0) <= 0) return false;
      if (availFilter === "Issued Out" && Number(b.available_copies || 0) > 0) return false;
      if (!query) return true;
      return [b.title, b.author, b.isbn, b.publisher, b.category, b.department, b.accession_no]
        .map((x) => s(x, "").toLowerCase())
        .some((x) => x.includes(query));
    });
    return [...list].sort((a, b) => {
      if (sortBy === "author") return s(a.author).localeCompare(s(b.author));
      if (sortBy === "year") return Number(b.year || 0) - Number(a.year || 0);
      if (sortBy === "available") return Number(b.available_copies || 0) - Number(a.available_copies || 0);
      return s(a.title).localeCompare(s(b.title));
    });
  }, [catalogue, q, catFilter, availFilter, fmtFilter, yearFilter, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filteredCatalogue.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const pagedCatalogue = filteredCatalogue.slice((safePage - 1) * pageSize, safePage * pageSize);

  return (
    <SectionCard
      title="Library Book Catalogue"
      subtitle="Search central inventory by title, author, ISBN, publisher, category or accession code"
      action={
        <div className="row" style={{ gap: 8, flexWrap: "wrap" }}>
          <select className="input" style={{ width: 150 }} value={catFilter} onChange={(e) => { setCatFilter(e.target.value); setPage(1); }}>
            {categories.map((c) => <option key={c} value={c}>{c === "All" ? "All Categories" : c}</option>)}
          </select>
          <select className="input" style={{ width: 135 }} value={availFilter} onChange={(e) => { setAvailFilter(e.target.value); setPage(1); }}>
            <option value="All">All Statuses</option>
            <option value="Available">Available Now</option>
            <option value="Issued Out">All Copies Out</option>
          </select>
          <select className="input" style={{ width: 135 }} value={fmtFilter} onChange={(e) => { setFmtFilter(e.target.value); setPage(1); }}>
            <option value="All">All Formats</option>
            <option value="Print">Print Book</option>
            <option value="Digital">Digital Copy</option>
          </select>
          <select className="input" style={{ width: 110 }} value={yearFilter} onChange={(e) => { setYearFilter(e.target.value); setPage(1); }}>
            {years.map((y) => <option key={y} value={y}>{y === "All" ? "All Years" : y}</option>)}
          </select>
          <select className="input" style={{ width: 145 }} value={sortBy} onChange={(e) => setSortBy(e.target.value as typeof sortBy)}>
            <option value="title">Sort: Title (A–Z)</option>
            <option value="author">Sort: Author (A–Z)</option>
            <option value="year">Sort: Year (Newest)</option>
            <option value="available">Sort: Available Copies</option>
          </select>
        </div>
      }
    >
      <div style={{ marginBottom: 14 }}>
        <div style={{ position: "relative" }}>
          <Search size={15} style={{ position: "absolute", left: 12, top: "50%", transform: "translateY(-50%)", color: "var(--text-secondary)" }} />
          <input
            className="input"
            style={{ paddingLeft: 36 }}
            placeholder="Search title, author, ISBN, publisher, subject, department or accession no..."
            value={q}
            onChange={(e) => { setQ(e.target.value); setPage(1); }}
          />
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(300px, 1fr))", gap: 14 }}>
        {pagedCatalogue.map((bk) => (
          <div
            key={s(bk.id)}
            className="card"
            style={{
              padding: 16,
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              gap: 10,
              border: "1px solid var(--border-subtle)",
            }}
          >
            <div>
              <div className="row" style={{ justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                <span className="pill info" style={{ fontSize: "0.72rem" }}>{s(bk.category)}</span>
                <StatusBadge value={bk.availability_status} />
              </div>
              <h4 style={{ fontSize: "0.96rem", fontWeight: 700, marginTop: 10, color: "var(--text-primary)" }}>
                {s(bk.title)}
              </h4>
              <p className="text-muted" style={{ fontSize: "0.81rem", marginTop: 2 }}>
                {s(bk.author)} · {s(bk.edition)} ({s(bk.year)})
              </p>
              <div style={{ fontSize: "0.78rem", color: "var(--text-secondary)", marginTop: 8, display: "grid", gap: 3 }}>
                <span>ISBN: <span className="tabular">{s(bk.isbn)}</span></span>
                <span>Shelf: {s(bk.shelf_location)}</span>
                <span>
                  Copies:{" "}
                  <strong>
                    {s(bk.available_copies, "0")} / {s(bk.total_copies, "0")}
                  </strong>{" "}
                  available · {s(bk.format)}
                </span>
              </div>
            </div>
            <div className="row" style={{ gap: 8, paddingTop: 8, borderTop: "1px solid var(--border-subtle)", flexWrap: "wrap" }}>
              <button type="button" className="btn outline sm" onClick={() => onDetails(bk)}>
                <Info size={13} /> Details
              </button>
              {Boolean(bk.can_reserve) && (
                <button type="button" className="btn primary sm" onClick={() => onReserve(bk)}>
                  <BookMarked size={13} /> {Number(bk.available_copies || 0) === 0 ? "Join Waitlist" : "Reserve"}
                </button>
              )}
              {Boolean(bk.already_issued) && <StatusBadge value="Issued" />}
              {Boolean(bk.already_reserved) && <StatusBadge value="Reserved" />}
              {bk.digital_resource ? (
                <button
                  type="button"
                  className="btn ghost sm"
                  onClick={() => onDigital(s((bk.digital_resource as Record<string, unknown>).id))}
                >
                  <ExternalLink size={13} /> Digital
                </button>
              ) : null}
            </div>
          </div>
        ))}
      </div>

      {filteredCatalogue.length === 0 && (
        <p className="text-muted" style={{ textAlign: "center", padding: 24 }}>
          No books match your search filters.
        </p>
      )}

      {totalPages > 1 && (
        <div className="row" style={{ justifyContent: "space-between", marginTop: 14 }}>
          <span className="text-muted" style={{ fontSize: "0.8rem" }}>
            Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, filteredCatalogue.length)} of{" "}
            {filteredCatalogue.length} titles
          </span>
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className="btn outline sm" disabled={safePage <= 1} onClick={() => setPage(safePage - 1)}>
              <ChevronLeft size={14} /> Prev
            </button>
            <button type="button" className="btn outline sm" disabled={safePage >= totalPages} onClick={() => setPage(safePage + 1)}>
              Next <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}
    </SectionCard>
  );
}
