import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/accountant/config";

export default function AccountantDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
