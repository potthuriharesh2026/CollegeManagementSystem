"use client";

import React from "react";
import { Lock } from "lucide-react";

export const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];
export const PHOTO_MIMES = ["image/png", "image/jpeg", "image/jpg", "image/webp"];
export const DOC_MIMES = ["application/pdf", "image/png", "image/jpeg", "image/jpg"];
export const MAX_PHOTO_BYTES = 500 * 1024;
export const MAX_DOC_BYTES = 2 * 1024 * 1024;

export function str(v: unknown, fallback = "—"): string {
  if (v === null || v === undefined || v === "") return fallback;
  return String(v);
}

export function fmtBytes(n: unknown): string {
  const bytes = Number(n || 0);
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function fmtDate(v: unknown): string {
  if (!v) return "—";
  return String(v).replace("T", " ").replace("Z", " UTC");
}

export function initials(name: string): string {
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("");
}

export function fileToDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ""));
    reader.onerror = () => reject(new Error("Could not read selected file"));
    reader.readAsDataURL(file);
  });
}

export function ReadOnlyField({ label, value }: { label: string; value: unknown }) {
  return (
    <div>
      <div className="kv-key" style={{ display: "inline-flex", alignItems: "center", gap: 4 }}>
        <Lock size={10} /> {label}
      </div>
      <div className="kv-val">{str(value)}</div>
    </div>
  );
}
