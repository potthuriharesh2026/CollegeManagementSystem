import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/faculty/config";

export default function FacultyDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
