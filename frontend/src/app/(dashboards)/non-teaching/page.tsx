import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/non-teaching-staff/config";

export default function NonTeachingDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
