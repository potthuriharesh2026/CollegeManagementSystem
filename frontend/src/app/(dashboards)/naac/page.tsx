import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/naac/config";

export default function NaacDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
