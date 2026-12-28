"use client";

import { useEffect } from "react";

export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error("Dashboard error:", error);
  }, [error]);

  return (
    <main className="main" style={{ margin: "60px auto", maxWidth: 480 }}>
      <div className="card" style={{ textAlign: "center" }}>
        <h1 className="page-title" style={{ marginBottom: 8 }}>Something went wrong</h1>
        <p className="text-muted" style={{ marginBottom: 16 }}>
          This page could not load. Try again or sign in again.
        </p>
        <button type="button" className="btn btn-primary" onClick={reset}>Try again</button>
      </div>
    </main>
  );
}
