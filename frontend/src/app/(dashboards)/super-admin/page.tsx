import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "./config";

export default function SuperAdminDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
