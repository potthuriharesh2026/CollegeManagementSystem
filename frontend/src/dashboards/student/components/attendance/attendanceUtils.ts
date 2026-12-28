export interface SessionRow {
  id: string;
  subject_code: string;
  subject_name: string;
  semester: number;
  faculty_name: string;
  date: string;
  day: string;
  period: string;
  session_type: string;
  room?: string;
  status: string;
  recorded_at?: string | null;
  locked?: boolean;
}

export interface SubjectRow {
  subject_code: string;
  subject_name: string;
  subject_type: string;
  semester: number;
  credits: number;
  faculty_name: string;
  conducted: number;
  attended: number;
  absent: number;
  approved_leaves: number;
  unrecorded: number;
  percentage: number | null;
  status: string;
  shortage: boolean;
  classes_needed: number;
  safe_misses: number;
  consecutive_absences: number;
  last_marked_at?: string | null;
}

export const DOC_MIMES = ["application/pdf", "image/png", "image/jpeg", "image/jpg"];
export const MAX_DOC_BYTES = 2 * 1024 * 1024;
export const MONTH_NAMES = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];
export const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function s(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export function fmtTimestamp(v: unknown): string {
  if (!v) return "Not yet recorded";
  return String(v).replace("T", " ").replace("Z", " UTC");
}

export function calcNeeded(attended: number, conducted: number, threshold: number): number {
  if (conducted <= 0 || threshold <= 0 || threshold >= 100) return 0;
  if ((attended / conducted) * 100 >= threshold) return 0;
  return Math.max(0, Math.ceil((threshold * conducted - 100 * attended) / (100 - threshold)));
}

export function calcSafeMisses(attended: number, conducted: number, threshold: number): number {
  if (conducted <= 0 || threshold <= 0) return 0;
  if ((attended / conducted) * 100 < threshold) return 0;
  return Math.max(0, Math.floor((100 * attended - threshold * conducted) / threshold));
}

export function isoWeekKey(isoDate: string): string {
  const parts = isoDate.split("-").map(Number);
  if (parts.length !== 3) return isoDate;
  const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
  const dayNum = d.getUTCDay() || 7;
  d.setUTCDate(d.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
  const weekNo = Math.ceil((((d.getTime() - yearStart.getTime()) / 86400000) + 1) / 7);
  return `${d.getUTCFullYear()}-W${String(weekNo).padStart(2, "0")}`;
}

export function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read file"));
    reader.readAsDataURL(file);
  });
}

export function csvCell(val: unknown): string {
  const raw = String(val ?? "").replace(/"/g, '""');
  return `"${raw}"`;
}
