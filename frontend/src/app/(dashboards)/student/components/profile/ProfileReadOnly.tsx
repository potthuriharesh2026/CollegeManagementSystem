"use client";

import React from "react";
import { GraduationCap, Lock } from "lucide-react";
import { SectionCard, StatusBadge } from "@/components/ui/Primitives";
import { ReadOnlyField } from "./profileUtils";

interface Props {
  admission: Record<string, unknown>;
  academic: Record<string, unknown>;
}

export default function ProfileReadOnly({ admission, academic }: Props) {
  return (
    <div className="grid-2">
      <SectionCard
        title="Admission Information"
        subtitle="Verified intake records (read-only)"
        action={<StatusBadge value={admission.admission_status || "Verified"} />}
      >
        <div className="kv-grid">
          <ReadOnlyField label="Admission Number" value={admission.admission_no} />
          <ReadOnlyField label="Admission Date" value={admission.admission_date} />
          <ReadOnlyField label="Admission Type" value={admission.admission_type} />
          <ReadOnlyField label="Admission Category" value={admission.admission_category} />
          <ReadOnlyField label="Entry Qualification" value={admission.entry_qualification} />
          <ReadOnlyField label="Previous Qualification" value={admission.previous_qualification} />
          <ReadOnlyField label="Previous Institution" value={admission.previous_institution} />
          <ReadOnlyField label="Entrance Exam Details" value={admission.entrance_exam} />
          <ReadOnlyField label="Academic Joining Year" value={admission.joining_year} />
          <div>
            <div className="kv-key" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
              <Lock size={10} /> Admission Status
            </div>
            <div className="kv-val"><StatusBadge value={admission.admission_status} /></div>
          </div>
        </div>
      </SectionCard>

      <SectionCard
        title="Academic Identity"
        subtitle="Synced from official Academic Admin enrollment records (read-only)"
        action={<span className="pill info"><GraduationCap size={12} /> Enrolled</span>}
      >
        <div className="kv-grid">
          <ReadOnlyField label="Course" value={academic.course} />
          <ReadOnlyField label="Branch" value={academic.branch} />
          <ReadOnlyField label="Regulation" value={academic.regulation} />
          <ReadOnlyField label="Academic Year" value={academic.academic_year} />
          <ReadOnlyField label="Current Year" value={academic.current_year ? `Year ${academic.current_year}` : "—"} />
          <ReadOnlyField label="Semester" value={academic.semester ? `Semester ${academic.semester}` : "—"} />
          <ReadOnlyField label="Section" value={academic.section} />
          <ReadOnlyField label="Batch" value={academic.batch} />
          <ReadOnlyField label="Roll Number" value={academic.roll_no} />
          <ReadOnlyField label="Class Advisor" value={academic.class_advisor} />
          <ReadOnlyField label="Head of Department (HOD)" value={academic.hod} />
          <ReadOnlyField label="Department" value={academic.department} />
        </div>
      </SectionCard>
    </div>
  );
}
