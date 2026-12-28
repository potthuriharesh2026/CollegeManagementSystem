"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Camera,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  GraduationCap,
  Lock,
  Pencil,
  Upload,
  Users,
} from "lucide-react";
import { boltFetch } from "@/services/apiClient";
import { Modal, ProgressBarRow, SectionCard, StatusBadge } from "@/components/ui/Primitives";
import {
  BLOOD_GROUPS,
  DOC_MIMES,
  MAX_DOC_BYTES,
  MAX_PHOTO_BYTES,
  PHOTO_MIMES,
  ReadOnlyField,
  fileToDataUrl,
  fmtBytes,
  fmtDate,
  initials,
  str,
} from "./profile/profileUtils";
import ProfileReadOnly from "./profile/ProfileReadOnly";

interface StudentProfileProps {
  data: Record<string, unknown>;
  onUpdated: (msg: string) => void;
}

export default function StudentProfile({ data, onUpdated }: StudentProfileProps) {
  const header = (data.header || data.profile || {}) as Record<string, unknown>;
  const personal = (data.personal || {}) as Record<string, unknown>;
  const contact = (data.contact || {}) as Record<string, unknown>;
  const guardians = (data.guardians || {}) as Record<string, unknown>;
  const g1 = (guardians.guardian_1 || {}) as Record<string, unknown>;
  const g2 = (guardians.guardian_2 || {}) as Record<string, unknown>;
  const emg = (guardians.emergency_contact || {}) as Record<string, unknown>;
  const admission = (data.admission || {}) as Record<string, unknown>;
  const academic = (data.academic || {}) as Record<string, unknown>;
  const documents = (Array.isArray(data.documents) ? data.documents : []) as Record<string, unknown>[];
  const requiredDocTypes = (Array.isArray(data.required_document_types) ? data.required_document_types : []) as string[];
  const completion = (data.completion || {}) as Record<string, unknown>;
  const compSections = (Array.isArray(completion.sections) ? completion.sections : []) as Record<string, unknown>[];
  const missingItems = (Array.isArray(completion.missing) ? completion.missing : []) as Record<string, unknown>[];

  // Photo state
  const photoInputRef = useRef<HTMLInputElement | null>(null);
  const [photoBusy, setPhotoBusy] = useState(false);

  // Inline section edit modes
  const [editSection, setEditSection] = useState<null | "personal" | "contact" | "guardians">(null);
  const [saving, setSaving] = useState(false);
  const [formErr, setFormErr] = useState("");

  const [personalForm, setPersonalForm] = useState({
    blood_group: "",
    nationality: "",
  });

  const [contactForm, setContactForm] = useState({
    phone: "",
    personal_email: "",
    alternate_phone: "",
    current_address: "",
    permanent_address: "",
    city: "",
    state: "",
    country: "",
    pin_code: "",
  });

  const [guardianForm, setGuardianForm] = useState({
    guardian_1_mobile: "",
    guardian_1_email: "",
    guardian_1_occupation: "",
    guardian_2_mobile: "",
    guardian_2_email: "",
    guardian_2_occupation: "",
    emergency_name: "",
    emergency_relationship: "",
    emergency_mobile: "",
  });

  // Documents modals
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [replaceTarget, setReplaceTarget] = useState<Record<string, unknown> | null>(null);
  const [docType, setDocType] = useState(requiredDocTypes[0] || "Government Photo ID (Aadhaar)");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [docErr, setDocErr] = useState("");
  const [docBusy, setDocBusy] = useState(false);
  const [previewDoc, setPreviewDoc] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    setPersonalForm({
      blood_group: String(personal.blood_group || ""),
      nationality: String(personal.nationality || ""),
    });
    setContactForm({
      phone: String(contact.phone || ""),
      personal_email: String(contact.personal_email || ""),
      alternate_phone: String(contact.alternate_phone || ""),
      current_address: String(contact.current_address || ""),
      permanent_address: String(contact.permanent_address || ""),
      city: String(contact.city || ""),
      state: String(contact.state || ""),
      country: String(contact.country || ""),
      pin_code: String(contact.pin_code || ""),
    });
    setGuardianForm({
      guardian_1_mobile: String(g1.mobile || ""),
      guardian_1_email: String(g1.email || ""),
      guardian_1_occupation: String(g1.occupation || ""),
      guardian_2_mobile: String(g2.mobile || ""),
      guardian_2_email: String(g2.email || ""),
      guardian_2_occupation: String(g2.occupation || ""),
      emergency_name: String(emg.name || ""),
      emergency_relationship: String(emg.relationship || ""),
      emergency_mobile: String(emg.mobile || ""),
    });
  }, [data]); // Sync form buffers whenever profile payload refreshes

  function openEdit(section: "personal" | "contact" | "guardians") {
    setFormErr("");
    setEditSection(section);
  }

  function jumpToSection(sectionKey: string) {
    const idMap: Record<string, string> = {
      header: "sec-header",
      personal: "sec-personal",
      contact: "sec-contact",
      guardians: "sec-guardians",
      documents: "sec-documents",
    };
    const el = document.getElementById(idMap[sectionKey] || "sec-header");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    if (sectionKey === "header") {
      photoInputRef.current?.click();
    } else if (sectionKey === "personal" || sectionKey === "contact" || sectionKey === "guardians") {
      openEdit(sectionKey);
    } else if (sectionKey === "documents") {
      setReplaceTarget(null);
      setDocType(requiredDocTypes[0] || "Transfer Certificate (TC)");
      setDocFile(null);
      setDocErr("");
      setUploadModalOpen(true);
    }
  }

  async function handlePhotoPick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setFormErr("");
    if (!PHOTO_MIMES.includes(file.type.toLowerCase())) {
      setFormErr("Profile photograph must be PNG, JPEG, or WebP.");
      return;
    }
    if (file.size > MAX_PHOTO_BYTES) {
      setFormErr("Profile photograph must be 500 KB or smaller.");
      return;
    }
    setPhotoBusy(true);
    try {
      const dataUrl = await fileToDataUrl(file);
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/profile/photo", {
        method: "POST",
        body: JSON.stringify({ file_name: file.name, mime_type: file.type, data_url: dataUrl }),
      });
      onUpdated(res.message || "Profile photograph updated.");
    } catch (err) {
      setFormErr(err instanceof Error ? err.message : "Failed to upload photograph.");
    } finally {
      setPhotoBusy(false);
    }
  }

  async function saveProfilePatch(payload: Record<string, string>) {
    setFormErr("");
    setSaving(true);
    try {
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/profile", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      setEditSection(null);
      onUpdated(res.message || "Profile saved immediately.");
    } catch (err) {
      setFormErr(err instanceof Error ? err.message : "Validation error saving profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDocSubmit(e: React.FormEvent) {
    e.preventDefault();
    setDocErr("");
    if (!docFile) {
      setDocErr("Please choose a file to upload (PDF, PNG, or JPEG).");
      return;
    }
    if (!DOC_MIMES.includes(docFile.type.toLowerCase())) {
      setDocErr("Only PDF, PNG, and JPEG files are accepted.");
      return;
    }
    if (docFile.size > MAX_DOC_BYTES) {
      setDocErr("Document file exceeds the 2 MB limit.");
      return;
    }
    setDocBusy(true);
    try {
      const dataUrl = await fileToDataUrl(docFile);
      const res = await boltFetch<{ ok: boolean; message?: string }>("/api/student/documents", {
        method: "POST",
        body: JSON.stringify({
          doc_id: replaceTarget ? String(replaceTarget.id) : null,
          doc_type: replaceTarget ? String(replaceTarget.doc_type) : docType,
          file_name: docFile.name,
          mime_type: docFile.type,
          data_url: dataUrl,
        }),
      });
      setUploadModalOpen(false);
      setReplaceTarget(null);
      setDocFile(null);
      onUpdated(res.message || "Document uploaded.");
    } catch (err) {
      setDocErr(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setDocBusy(false);
    }
  }

  function downloadDocument(doc: Record<string, unknown>) {
    const dataUrl = typeof doc.data_url === "string" && doc.data_url ? doc.data_url : null;
    if (dataUrl) {
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = str(doc.file_name, "document");
      a.click();
      return;
    }
    // Seeded archival record without binary blob: download an institutional verification summary
    const summary = [
      "CAMPUS MANAGEMENT SYSTEM — STUDENT DOCUMENT RECORD",
      `Student: ${str(header.full_name)} (${str(header.roll_no)})`,
      `Document Type: ${str(doc.doc_type)}`,
      `File Name: ${str(doc.file_name)}`,
      `Verification Status: ${str(doc.status)}`,
      `Uploaded At: ${fmtDate(doc.uploaded_at)}`,
      `Remarks: ${str(doc.remarks)}`,
    ].join("\n");
    const blob = new Blob([summary], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${str(doc.id, "document")}_record.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const fullName = str(header.full_name, "Student");
  const photoUrl = typeof header.photo_url === "string" && header.photo_url ? header.photo_url : null;
  const pct = Number(completion.percentage ?? 0);

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="cms-page-head">
        <div>
          <h1 className="page-title">My Profile</h1>
          <p className="text-muted" style={{ margin: "2px 0 0" }}>
            Official student identity, contact records, guardians, and uploaded documents
          </p>
        </div>
        <span className="pill info" style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
          <Lock size={12} /> Academic fields locked by institution
        </span>
      </div>

      {formErr && (
        <div className="alert alert-err" role="alert">
          <span>{formErr}</span>
          <button type="button" className="btn btn-sm" onClick={() => setFormErr("")}>Dismiss</button>
        </div>
      )}

      {/* Section 1: Student Profile Header */}
      <section id="sec-header" className="cms-welcome-card">
        <div className="row" style={{ alignItems: "flex-start", gap: 18, flexWrap: "wrap" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
            <div style={{ position: "relative" }}>
              {photoUrl ? (
                <img
                  src={photoUrl}
                  alt={fullName}
                  style={{
                    width: 78,
                    height: 78,
                    borderRadius: 12,
                    objectFit: "cover",
                    border: "2px solid var(--color-border)",
                    display: "block",
                  }}
                />
              ) : (
                <div
                  style={{
                    width: 78,
                    height: 78,
                    borderRadius: 12,
                    background: "var(--color-primary)",
                    color: "#fff",
                    display: "grid",
                    placeItems: "center",
                    fontSize: 24,
                    fontWeight: 700,
                    letterSpacing: "0.02em",
                  }}
                >
                  {initials(fullName)}
                </div>
              )}
              <input
                ref={photoInputRef}
                type="file"
                accept="image/png,image/jpeg,image/webp"
                style={{ display: "none" }}
                onChange={handlePhotoPick}
              />
            </div>

            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 10, flexWrap: "wrap" }}>
                <h2 className="page-title" style={{ margin: 0 }}>{fullName}</h2>
                <StatusBadge value={header.status || "Active"} />
              </div>
              <p className="text-muted" style={{ margin: "4px 0 8px" }}>
                {str(header.course)} – {str(header.branch)} · Year {str(header.current_year)} · Semester {str(header.semester)} · Section {str(header.section)} ({str(header.batch)})
              </p>
              <button
                type="button"
                className="btn btn-outline btn-sm"
                disabled={photoBusy}
                onClick={() => photoInputRef.current?.click()}
              >
                <Camera size={14} /> {photoBusy ? "Uploading..." : photoUrl ? "Change Photo" : "Upload Photo"}
              </button>
              <span className="text-muted" style={{ fontSize: 11.5, marginLeft: 10 }}>
                PNG/JPG/WebP up to 500 KB
              </span>
            </div>
          </div>
        </div>

        <div className="cms-welcome-meta">
          <ReadOnlyField label="Student ID" value={header.student_id} />
          <ReadOnlyField label="Roll Number" value={header.roll_no} />
          <ReadOnlyField label="Admission Number" value={header.admission_no} />
          <ReadOnlyField label="Registration Number" value={header.reg_no} />
        </div>
      </section>

      {/* Section 8: Profile Completion */}
      <SectionCard
        title={`Profile Completion · ${pct}%`}
        subtitle={`${str(completion.completed_count, "0")} of ${str(completion.total_count, "0")} required profile items & documents satisfied`}
        action={
          pct === 100 ? (
            <span className="pill ok"><CheckCircle2 size={12} /> Complete</span>
          ) : (
            <span className="pill warn">{missingItems.length} Action(s) Needed</span>
          )
        }
      >
        <div className="stack" style={{ gap: 12 }}>
          <ProgressBarRow
            label="Overall Profile Completeness"
            valueLabel={`${pct}%`}
            percent={pct}
            color={pct >= 85 ? "var(--color-success)" : "var(--color-warning)"}
          />

          <div className="grid-2" style={{ gap: 10 }}>
            {compSections.map((sec) => (
              <div key={String(sec.key)} className="list-item" style={{ padding: "8px 12px" }}>
                <span style={{ fontSize: 13, fontWeight: 500 }}>{str(sec.title)}</span>
                <span className="tabular" style={{ fontSize: 12.5, fontWeight: 600, color: Number(sec.percentage) === 100 ? "var(--color-success)" : "var(--color-warning)" }}>
                  {str(sec.completed)}/{str(sec.total)} ({str(sec.percentage)}%)
                </span>
              </div>
            ))}
          </div>

          {missingItems.length > 0 && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
              <span className="text-muted" style={{ fontSize: 12, fontWeight: 600 }}>Incomplete:</span>
              {missingItems.map((m) => (
                <button
                  key={String(m.key)}
                  type="button"
                  className="btn btn-sm btn-outline"
                  onClick={() => jumpToSection(String(m.section))}
                >
                  + {str(m.label)}
                </button>
              ))}
            </div>
          )}
        </div>
      </SectionCard>

      {/* Section 2 & 3: Personal + Contact Information */}
      <div className="grid-2">
        <div id="sec-personal">
          <SectionCard
            title="Personal Information"
            subtitle="Official identity fields are locked; Blood Group & Nationality save immediately"
            action={
              editSection === "personal" ? (
                <span className="badge">Editing</span>
              ) : (
                <button type="button" className="btn btn-sm btn-outline" onClick={() => openEdit("personal")}>
                  <Pencil size={13} /> Edit
                </button>
              )
            }
          >
            <div className="kv-grid" style={{ marginBottom: editSection === "personal" ? 14 : 0 }}>
              <ReadOnlyField label="Full Name" value={personal.full_name} />
              <ReadOnlyField label="Date of Birth" value={personal.dob} />
              <ReadOnlyField label="Gender" value={personal.gender} />
              <ReadOnlyField label="Admission Category" value={personal.admission_category} />
              {editSection !== "personal" && (
                <>
                  <div>
                    <div className="kv-key">Blood Group (Editable)</div>
                    <div className="kv-val">{str(personal.blood_group)}</div>
                  </div>
                  <div>
                    <div className="kv-key">Nationality (Editable)</div>
                    <div className="kv-val">{str(personal.nationality)}</div>
                  </div>
                </>
              )}
            </div>

            {editSection === "personal" && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  saveProfilePatch(personalForm);
                }}
                className="stack"
              >
                <div className="form-grid">
                  <div className="field">
                    <label>Blood Group</label>
                    <select
                      value={personalForm.blood_group}
                      onChange={(e) => setPersonalForm((p) => ({ ...p, blood_group: e.target.value }))}
                    >
                      <option value="">Select blood group</option>
                      {BLOOD_GROUPS.map((bg) => (
                        <option key={bg} value={bg}>{bg}</option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label>Nationality</label>
                    <input
                      value={personalForm.nationality}
                      onChange={(e) => setPersonalForm((p) => ({ ...p, nationality: e.target.value }))}
                      placeholder="e.g. Indian"
                      required
                    />
                  </div>
                </div>
                <div className="row" style={{ justifyContent: "flex-end" }}>
                  <button type="button" className="btn btn-sm" onClick={() => setEditSection(null)}>Cancel</button>
                  <button type="submit" className="btn btn-sm btn-primary" disabled={saving}>
                    {saving ? "Saving..." : "Save Changes"}
                  </button>
                </div>
              </form>
            )}
          </SectionCard>
        </div>

        <div id="sec-contact">
          <SectionCard
            title="Contact Information"
            subtitle="Changes to personal contact details take effect immediately without approval"
            action={
              editSection === "contact" ? (
                <span className="badge">Editing</span>
              ) : (
                <button type="button" className="btn btn-sm btn-outline" onClick={() => openEdit("contact")}>
                  <Pencil size={13} /> Edit
                </button>
              )
            }
          >
            {editSection !== "contact" ? (
              <div className="kv-grid">
                <div>
                  <div className="kv-key">Personal Mobile</div>
                  <div className="kv-val">{str(contact.phone)}</div>
                </div>
                <ReadOnlyField label="College Email" value={contact.college_email} />
                <div>
                  <div className="kv-key">Personal Email</div>
                  <div className="kv-val">{str(contact.personal_email)}</div>
                </div>
                <div>
                  <div className="kv-key">Alternate Mobile</div>
                  <div className="kv-val">{str(contact.alternate_phone)}</div>
                </div>
                <div style={{ gridColumn: "1 / -1" }}>
                  <div className="kv-key">Current Address</div>
                  <div className="kv-val">{str(contact.current_address)}</div>
                </div>
                <div style={{ gridColumn: "1 / -1" }}>
                  <div className="kv-key">Permanent Address</div>
                  <div className="kv-val">{str(contact.permanent_address)}</div>
                </div>
                <div>
                  <div className="kv-key">City / State</div>
                  <div className="kv-val">{str(contact.city)}, {str(contact.state)}</div>
                </div>
                <div>
                  <div className="kv-key">Country & PIN Code</div>
                  <div className="kv-val">{str(contact.country)} – {str(contact.pin_code)}</div>
                </div>
              </div>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  saveProfilePatch(contactForm);
                }}
                className="stack"
              >
                <div className="form-grid">
                  <div className="field">
                    <label>Personal Mobile</label>
                    <input
                      value={contactForm.phone}
                      onChange={(e) => setContactForm((c) => ({ ...c, phone: e.target.value }))}
                      placeholder="10-digit mobile number"
                      required
                    />
                  </div>
                  <div className="field">
                    <label>Alternate Mobile</label>
                    <input
                      value={contactForm.alternate_phone}
                      onChange={(e) => setContactForm((c) => ({ ...c, alternate_phone: e.target.value }))}
                      placeholder="Optional alternate phone"
                    />
                  </div>
                  <div className="field">
                    <label>Personal Email</label>
                    <input
                      type="email"
                      value={contactForm.personal_email}
                      onChange={(e) => setContactForm((c) => ({ ...c, personal_email: e.target.value }))}
                      placeholder="name@example.com"
                      required
                    />
                  </div>
                  <div className="field">
                    <label>College Email (Read-Only)</label>
                    <input value={str(contact.college_email)} disabled />
                  </div>
                </div>
                <div className="field">
                  <label>Current Address</label>
                  <input
                    value={contactForm.current_address}
                    onChange={(e) => setContactForm((c) => ({ ...c, current_address: e.target.value }))}
                    required
                  />
                </div>
                <div className="field">
                  <label>Permanent Address</label>
                  <input
                    value={contactForm.permanent_address}
                    onChange={(e) => setContactForm((c) => ({ ...c, permanent_address: e.target.value }))}
                    required
                  />
                </div>
                <div className="form-grid">
                  <div className="field">
                    <label>City</label>
                    <input value={contactForm.city} onChange={(e) => setContactForm((c) => ({ ...c, city: e.target.value }))} required />
                  </div>
                  <div className="field">
                    <label>State</label>
                    <input value={contactForm.state} onChange={(e) => setContactForm((c) => ({ ...c, state: e.target.value }))} required />
                  </div>
                  <div className="field">
                    <label>Country</label>
                    <input value={contactForm.country} onChange={(e) => setContactForm((c) => ({ ...c, country: e.target.value }))} required />
                  </div>
                  <div className="field">
                    <label>PIN Code</label>
                    <input value={contactForm.pin_code} onChange={(e) => setContactForm((c) => ({ ...c, pin_code: e.target.value }))} required />
                  </div>
                </div>
                <div className="row" style={{ justifyContent: "flex-end" }}>
                  <button type="button" className="btn btn-sm" onClick={() => setEditSection(null)}>Cancel</button>
                  <button type="submit" className="btn btn-sm btn-primary" disabled={saving}>
                    {saving ? "Saving..." : "Save Contact Details"}
                  </button>
                </div>
              </form>
            )}
          </SectionCard>
        </div>
      </div>

      {/* Section 4: Parent & Guardian Information */}
      <div id="sec-guardians">
        <SectionCard
          title="Parent & Guardian Information"
          subtitle="Guardian names and relationships are institutionally verified; contact numbers, emails, occupations & emergency contact can be updated"
          action={
            editSection === "guardians" ? (
              <span className="badge">Editing</span>
            ) : (
              <button type="button" className="btn btn-sm btn-outline" onClick={() => openEdit("guardians")}>
                <Users size={13} /> Edit Permitted Fields
              </button>
            )
          }
        >
          {editSection !== "guardians" ? (
            <div className="grid-2" style={{ gap: 16 }}>
              <div className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
                <div className="row" style={{ marginBottom: 10 }}>
                  <strong style={{ fontSize: 13.5 }}>Guardian 1</strong>
                  <span className="badge">{str(g1.relationship, "Primary")}</span>
                </div>
                <div className="kv-grid">
                  <ReadOnlyField label="Name" value={g1.name} />
                  <ReadOnlyField label="Relationship" value={g1.relationship} />
                  <div><div className="kv-key">Mobile</div><div className="kv-val">{str(g1.mobile)}</div></div>
                  <div><div className="kv-key">Occupation</div><div className="kv-val">{str(g1.occupation)}</div></div>
                  <div style={{ gridColumn: "1 / -1" }}><div className="kv-key">Email</div><div className="kv-val">{str(g1.email)}</div></div>
                </div>
              </div>

              <div className="card" style={{ padding: 14, background: "var(--color-bg)" }}>
                <div className="row" style={{ marginBottom: 10 }}>
                  <strong style={{ fontSize: 13.5 }}>Guardian 2 & Emergency Contact</strong>
                  <span className="badge">{str(g2.relationship, "Secondary")}</span>
                </div>
                <div className="kv-grid">
                  <ReadOnlyField label="Guardian 2 Name" value={g2.name} />
                  <ReadOnlyField label="Relationship" value={g2.relationship} />
                  <div><div className="kv-key">Guardian 2 Mobile</div><div className="kv-val">{str(g2.mobile)}</div></div>
                  <div><div className="kv-key">Occupation</div><div className="kv-val">{str(g2.occupation)}</div></div>
                  <div><div className="kv-key">Guardian 2 Email</div><div className="kv-val">{str(g2.email)}</div></div>
                  <div>
                    <div className="kv-key">Emergency Contact</div>
                    <div className="kv-val">{str(emg.name)} ({str(emg.relationship)}) · {str(emg.mobile)}</div>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                saveProfilePatch(guardianForm);
              }}
              className="stack"
            >
              <div className="grid-2" style={{ gap: 16 }}>
                <div className="stack">
                  <strong style={{ fontSize: 13 }}>Guardian 1 ({str(g1.name)} · {str(g1.relationship)})</strong>
                  <div className="field">
                    <label>Mobile</label>
                    <input value={guardianForm.guardian_1_mobile} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_1_mobile: e.target.value }))} />
                  </div>
                  <div className="field">
                    <label>Email</label>
                    <input type="email" value={guardianForm.guardian_1_email} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_1_email: e.target.value }))} />
                  </div>
                  <div className="field">
                    <label>Occupation</label>
                    <input value={guardianForm.guardian_1_occupation} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_1_occupation: e.target.value }))} />
                  </div>
                </div>

                <div className="stack">
                  <strong style={{ fontSize: 13 }}>Guardian 2 ({str(g2.name)} · {str(g2.relationship)})</strong>
                  <div className="field">
                    <label>Mobile</label>
                    <input value={guardianForm.guardian_2_mobile} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_2_mobile: e.target.value }))} />
                  </div>
                  <div className="field">
                    <label>Email</label>
                    <input type="email" value={guardianForm.guardian_2_email} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_2_email: e.target.value }))} />
                  </div>
                  <div className="field">
                    <label>Occupation</label>
                    <input value={guardianForm.guardian_2_occupation} onChange={(e) => setGuardianForm((f) => ({ ...f, guardian_2_occupation: e.target.value }))} />
                  </div>
                </div>
              </div>

              <div style={{ borderTop: "1px solid var(--color-border)", paddingTop: 12 }}>
                <strong style={{ fontSize: 13, display: "block", marginBottom: 8 }}>Emergency Contact Details</strong>
                <div className="form-grid">
                  <div className="field">
                    <label>Emergency Contact Name</label>
                    <input value={guardianForm.emergency_name} onChange={(e) => setGuardianForm((f) => ({ ...f, emergency_name: e.target.value }))} required />
                  </div>
                  <div className="field">
                    <label>Relationship</label>
                    <input value={guardianForm.emergency_relationship} onChange={(e) => setGuardianForm((f) => ({ ...f, emergency_relationship: e.target.value }))} required />
                  </div>
                  <div className="field">
                    <label>Emergency Mobile</label>
                    <input value={guardianForm.emergency_mobile} onChange={(e) => setGuardianForm((f) => ({ ...f, emergency_mobile: e.target.value }))} required />
                  </div>
                </div>
              </div>

              <div className="row" style={{ justifyContent: "flex-end" }}>
                <button type="button" className="btn btn-sm" onClick={() => setEditSection(null)}>Cancel</button>
                <button type="submit" className="btn btn-sm btn-primary" disabled={saving}>
                  {saving ? "Saving..." : "Save Guardian Details"}
                </button>
              </div>
            </form>
          )}
        </SectionCard>
      </div>

      {/* Section 5 & 6: Read-Only Admission Information & Academic Identity */}
      <ProfileReadOnly admission={admission} academic={academic} />

      {/* Section 7: Documents & Certificates */}
      <div id="sec-documents">
        <SectionCard
          title={`Documents & Certificates (${documents.length})`}
          subtitle="Verified documents are locked; documents needing attention can be replaced or resubmitted (PDF/PNG/JPG up to 2 MB)"
          action={
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => {
                setReplaceTarget(null);
                setDocType(requiredDocTypes[0] || "Government Photo ID (Aadhaar)");
                setDocFile(null);
                setDocErr("");
                setUploadModalOpen(true);
              }}
            >
              <Upload size={13} /> Upload Document
            </button>
          }
        >
          {documents.length === 0 ? (
            <p className="text-muted" style={{ margin: 0 }}>No documents uploaded yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Document</th>
                    <th>File & Size</th>
                    <th>Upload Date</th>
                    <th>Verification Status</th>
                    <th>Remarks</th>
                    <th style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {documents.map((doc) => {
                    const statusStr = str(doc.status, "Uploaded");
                    const isVerified = statusStr === "Verified";
                    return (
                      <tr key={String(doc.id)}>
                        <td><strong>{str(doc.doc_type)}</strong></td>
                        <td>
                          <div>{str(doc.file_name)}</div>
                          <div className="text-muted" style={{ fontSize: 11.5 }}>
                            {str(doc.file_type)} · {fmtBytes(doc.file_size)}
                          </div>
                        </td>
                        <td className="tabular">{fmtDate(doc.uploaded_at)}</td>
                        <td><StatusBadge value={statusStr} /></td>
                        <td className="text-muted">{str(doc.remarks)}</td>
                        <td>
                          <div style={{ display: "flex", gap: 6, justifyContent: "flex-end", flexWrap: "wrap" }}>
                            <button type="button" className="btn btn-sm btn-outline" onClick={() => setPreviewDoc(doc)}>
                              <Eye size={13} /> View
                            </button>
                            <button type="button" className="btn btn-sm btn-outline" onClick={() => downloadDocument(doc)}>
                              <Download size={13} /> Download
                            </button>
                            {isVerified ? (
                              <span className="text-muted" style={{ fontSize: 11.5, display: "inline-flex", alignItems: "center", gap: 3, padding: "0 6px" }}>
                                <Lock size={11} /> Verified
                              </span>
                            ) : (
                              <button
                                type="button"
                                className="btn btn-sm btn-primary"
                                onClick={() => {
                                  setReplaceTarget(doc);
                                  setDocType(str(doc.doc_type));
                                  setDocFile(null);
                                  setDocErr("");
                                  setUploadModalOpen(true);
                                }}
                              >
                                <Upload size={13} /> {statusStr === "Resubmission Required" || statusStr === "Rejected" ? "Resubmit" : "Replace"}
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </SectionCard>
      </div>

      {/* Document Upload / Replace Modal */}
      <Modal
        open={uploadModalOpen}
        title={replaceTarget ? `Replace Document · ${str(replaceTarget.doc_type)}` : "Upload Student Document"}
        onClose={() => setUploadModalOpen(false)}
      >
        <p className="text-muted" style={{ marginTop: 0 }}>
          Uploaded files enter <strong>{replaceTarget ? "Under Verification" : "Uploaded"}</strong> status automatically. Only authorized Student Section staff can mark documents as Verified.
        </p>
        {docErr && <div className="alert alert-err" style={{ marginBottom: 12 }}>{docErr}</div>}
        <form onSubmit={handleDocSubmit} className="stack">
          <div className="field">
            <label>Document Type</label>
            {replaceTarget ? (
              <input value={str(replaceTarget.doc_type)} disabled />
            ) : (
              <select value={docType} onChange={(e) => setDocType(e.target.value)}>
                {requiredDocTypes.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
                <option value="Other Supporting Document">Other Supporting Document</option>
              </select>
            )}
          </div>
          <div className="field">
            <label>Select File (PDF, PNG, or JPEG · max 2 MB)</label>
            <input
              type="file"
              accept=".pdf,image/png,image/jpeg"
              onChange={(e) => setDocFile(e.target.files?.[0] || null)}
              required
            />
          </div>
          <div className="row" style={{ justifyContent: "flex-end", marginTop: 6 }}>
            <button type="button" className="btn" onClick={() => setUploadModalOpen(false)}>Cancel</button>
            <button type="submit" className="btn btn-primary" disabled={docBusy}>
              {docBusy ? "Uploading..." : replaceTarget ? "Submit Replacement" : "Upload Document"}
            </button>
          </div>
        </form>
      </Modal>

      {/* Document Preview Modal */}
      <Modal
        open={!!previewDoc}
        title={previewDoc ? str(previewDoc.doc_type, "Document Preview") : "Document Preview"}
        onClose={() => setPreviewDoc(null)}
      >
        {previewDoc && (
          <div className="stack" style={{ gap: 12 }}>
            <div className="kv-grid">
              <div><div className="kv-key">File Name</div><div className="kv-val">{str(previewDoc.file_name)}</div></div>
              <div><div className="kv-key">Status</div><div className="kv-val"><StatusBadge value={previewDoc.status} /></div></div>
              <div><div className="kv-key">File Type</div><div className="kv-val">{str(previewDoc.file_type)}</div></div>
              <div><div className="kv-key">Uploaded</div><div className="kv-val">{fmtDate(previewDoc.uploaded_at)}</div></div>
            </div>

            {typeof previewDoc.data_url === "string" && previewDoc.data_url ? (
              String(previewDoc.file_type).startsWith("image/") ? (
                <img
                  src={previewDoc.data_url}
                  alt={str(previewDoc.file_name)}
                  style={{ maxWidth: "100%", maxHeight: 380, objectFit: "contain", borderRadius: 8, border: "1px solid var(--color-border)" }}
                />
              ) : (
                <iframe
                  src={previewDoc.data_url}
                  title={str(previewDoc.file_name)}
                  style={{ width: "100%", height: 380, borderRadius: 8, border: "1px solid var(--color-border)" }}
                />
              )
            ) : (
              <div className="card" style={{ background: "var(--color-bg)", textAlign: "center", padding: 24 }}>
                <FileText size={32} color="var(--color-primary)" style={{ marginBottom: 8 }} />
                <div style={{ fontWeight: 600 }}>{str(previewDoc.file_name)}</div>
                <p className="text-muted" style={{ margin: "6px 0 0", fontSize: 12.5 }}>
                  Institutional record verified on file ({str(previewDoc.remarks)}). Upload a new file if replacement is allowed, or download the record summary.
                </p>
              </div>
            )}

            <div className="row" style={{ justifyContent: "flex-end" }}>
              <button type="button" className="btn btn-outline" onClick={() => downloadDocument(previewDoc)}>
                <Download size={14} /> Download
              </button>
              <button type="button" className="btn btn-primary" onClick={() => setPreviewDoc(null)}>Close</button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
