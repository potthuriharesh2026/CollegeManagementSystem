"use client";

import React from "react";
import type { FacultyRecord } from "@/app/(dashboards)/faculty/components/FacultyShared";
import {
  HodClassesView,
  HodDepartmentProfileView,
  HodFacultyView,
  HodStudentsView,
  HodSubjectAllocationView,
  HodWorkloadView,
} from "./HodAcademic";
import {
  HodAssignmentsView,
  HodAttendanceView,
  HodExamReadinessView,
  HodMarksView,
  HodMentoringView,
  HodResultsView,
} from "./HodMonitoring";
import {
  HodAnnouncementsView,
  HodFacultyLeavesView,
  HodLabsView,
  HodNaacView,
  HodReportsView,
  HodResourcesView,
  HodStudentRequestsView,
} from "./HodAdmin";

export const CUSTOM_HOD_MODULES = new Set([
  "Department Profile",
  "Department Faculty",
  "Department Students",
  "Subject Allocation",
  "Class and Section Management",
  "Faculty Workload",
  "Attendance Monitoring",
  "Attendance Reports",
  "Assignment and Assessment Monitoring",
  "Internal Marks Monitoring",
  "Examination Readiness",
  "Student Academic Performance",
  "Backlog Monitoring",
  "Student Mentoring",
  "Faculty Leave and Requests",
  "Department Events",
  "Department Resources",
  "Laboratories",
  "Department Inventory",
  "Student Requests",
  "NAAC Data and Evidence",
  "Department Reports",
  "Department Notifications",
]);

export default function HodModuleView({
  active,
  data,
  onUpdated,
}: {
  active: string;
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  switch (active) {
    case "Department Profile":
      return <HodDepartmentProfileView data={data} />;
    case "Department Faculty":
      return <HodFacultyView data={data} />;
    case "Department Students":
      return <HodStudentsView data={data} />;
    case "Subject Allocation":
      return <HodSubjectAllocationView data={data} />;
    case "Class and Section Management":
      return <HodClassesView data={data} />;
    case "Faculty Workload":
      return <HodWorkloadView data={data} />;
    case "Attendance Monitoring":
      return <HodAttendanceView data={data} onUpdated={onUpdated} />;
    case "Attendance Reports":
      return <HodAttendanceView data={data} onUpdated={onUpdated} isReport />;
    case "Assignment and Assessment Monitoring":
      return <HodAssignmentsView data={data} />;
    case "Internal Marks Monitoring":
      return <HodMarksView data={data} />;
    case "Examination Readiness":
      return <HodExamReadinessView data={data} />;
    case "Student Academic Performance":
      return <HodResultsView data={data} />;
    case "Backlog Monitoring":
      return <HodResultsView data={data} backlogOnly />;
    case "Student Mentoring":
      return <HodMentoringView data={data} />;
    case "Faculty Leave and Requests":
      return <HodFacultyLeavesView data={data} onUpdated={onUpdated} />;
    case "NAAC Data and Evidence":
      return <HodNaacView data={data} onUpdated={onUpdated} />;
    case "Department Notifications":
      return <HodAnnouncementsView data={data} onUpdated={onUpdated} />;
    case "Department Events":
      return <HodAnnouncementsView data={data} onUpdated={onUpdated} isEvents />;
    case "Department Resources":
      return <HodResourcesView data={data} />;
    case "Laboratories":
      return <HodLabsView data={data} />;
    case "Department Inventory":
      return <HodLabsView data={data} isInventory />;
    case "Student Requests":
      return <HodStudentRequestsView data={data} onUpdated={onUpdated} />;
    case "Department Reports":
      return <HodReportsView data={data} />;
    default:
      return null;
  }
}
