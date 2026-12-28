"use client";

import React from "react";
import { BookMarked } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { s } from "./libraryUtils";

interface Props {
  reservations: Record<string, unknown>[];
  busy: boolean;
  onCancel: (id: string) => void;
  onBrowse: () => void;
}

export default function ReservationsTab({ reservations, busy, onCancel, onBrowse }: Props) {
  return (
    <SectionCard
      title="Book Reservations & Waiting Queue"
      subtitle="Track requested holds, availability queue positions, collection deadlines, or cancel active requests"
      action={
        <button type="button" className="btn primary sm" onClick={onBrowse}>
          <BookMarked size={14} /> Reserve from Catalogue
        </button>
      }
    >
      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Reservation ID</th>
              <th>Book Title</th>
              <th>Desk</th>
              <th>Requested</th>
              <th>Queue / Deadline</th>
              <th>Status</th>
              <th>Librarian Remarks</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            {reservations.map((r) => {
              const cancellable = ["Requested", "Under Review", "Approved", "Waiting for Availability", "Available for Collection"].includes(s(r.status));
              return (
                <tr key={s(r.id)}>
                  <td className="tabular">{s(r.id)}</td>
                  <td>
                    <strong>{s(r.book_title)}</strong>
                    <div className="text-muted" style={{ fontSize: "0.75rem" }}>{s(r.catalogue_ref)}</div>
                  </td>
                  <td>{s(r.collection_desk)}</td>
                  <td className="tabular">{s(r.requested_date)}</td>
                  <td className="tabular">
                    {r.collection_deadline
                      ? `Collect by ${s(r.collection_deadline)}`
                      : r.queue_position
                      ? `Queue #${s(r.queue_position)}`
                      : "—"}
                  </td>
                  <td><StatusBadge value={r.status} /></td>
                  <td className="text-muted">{s(r.librarian_remarks)}</td>
                  <td>
                    {cancellable ? (
                      <button type="button" className="btn outline sm" disabled={busy} onClick={() => onCancel(s(r.id))}>
                        Cancel
                      </button>
                    ) : (
                      <span className="text-muted">—</span>
                    )}
                  </td>
                </tr>
              );
            })}
            {reservations.length === 0 && (
              <tr><td colSpan={8} className="text-muted">No book reservations recorded.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </SectionCard>
  );
}
