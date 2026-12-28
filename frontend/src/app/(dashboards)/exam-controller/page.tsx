import DashboardShell from "@/components/layout/DashboardShell";
import { DASHBOARD_CONFIG } from "@/dashboards/exam-controller/config";

export default function ExamControllerDashboardPage() {
  return <DashboardShell {...DASHBOARD_CONFIG} />;
}
