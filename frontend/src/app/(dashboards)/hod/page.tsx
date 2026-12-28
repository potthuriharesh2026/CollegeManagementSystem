import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/hod/config";

export default function HodDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
