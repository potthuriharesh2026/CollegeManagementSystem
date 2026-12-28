import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/student/config";

export default function StudentDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
