import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/super-admin/config";

export default function SuperAdminDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
