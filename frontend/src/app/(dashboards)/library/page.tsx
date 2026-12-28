import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/library/config";

export default function LibraryDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
