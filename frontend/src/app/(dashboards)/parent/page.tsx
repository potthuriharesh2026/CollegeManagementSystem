import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/parent/config";

export default function ParentDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
