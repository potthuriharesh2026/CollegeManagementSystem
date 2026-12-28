import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/academic-admin/config";

export default function AcademicAdminDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
