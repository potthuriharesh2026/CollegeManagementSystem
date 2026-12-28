"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { getStoredUser, getToken } from "@/services/apiClient";
import { dashboardPathForRole } from "@/config/roles";

export default function DashboardsRedirectPage() {
  const router = useRouter();

  useEffect(() => {
    const token = getToken();
    const user = getStoredUser();
    if (!token || !user) {
      router.replace("/login");
      return;
    }
    router.replace(dashboardPathForRole(user.role));
  }, [router]);

  return (
    <main className="main" style={{ margin: "60px auto", maxWidth: 420 }}>
      <div className="card" style={{ textAlign: "center" }}>
        <h2>Redirecting to your dashboard…</h2>
        <p className="muted" style={{ margin: 0 }}>Role-based access control is active.</p>
      </div>
    </main>
  );
}
