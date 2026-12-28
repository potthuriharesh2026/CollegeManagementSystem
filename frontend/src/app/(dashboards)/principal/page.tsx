import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/principal/config";

export default function PrincipalDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
