"use client";

import React from "react";
import type { FacultyRecord } from "@/app/(dashboards)/faculty/components/FacultyShared";
import {
  AcademicYearView,
  CourseBranchView,
  DepartmentMappingView,
  RegulationManagementView,
  SemesterManagementView,
} from "./AcademicStructure";
import {
  CreditStructureView,
  CurriculumManagementView,
  ElectiveManagementView,
  SubjectManagementView,
} from "./AcademicCurriculum";
import {
  BatchManagementView,
  ClassSectionView,
  FacultyAllocationView,
  StudentAcademicMappingView,
  StudentEnrollmentView,
} from "./AcademicMapping";
import {
  AcademicCalendarView,
  AcademicNotificationsView,
  AcademicProgressionView,
  AcademicReportsView,
  AcademicRequestsView,
  AcademicTimetableView,
} from "./AcademicOperations";

export const CUSTOM_ACADEMIC_ADMIN_MODULES = new Set([
  "Academic Year Management",
  "Course Management",
  "Branch Management",
  "Regulation Management",
  "Semester Management",
  "Department Academic Mapping",
  "Subject Management",
  "Curriculum Management",
  "Credit Structure",
  "Elective Management",
  "Student Enrollment",
  "Student Academic Mapping",
  "Faculty Subject Assignment",
  "Class and Section Management",
  "Batch Management",
  "Academic Calendar",
  "Academic Timetable Management",
  "Academic Progression",
  "Academic Requests",
  "Academic Notifications",
  "Academic Reports",
]);

export default function AcademicAdminModuleView({
  active,
  data,
  onUpdated,
}: {
  active: string;
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
}) {
  switch (active) {
    case "Academic Year Management":
      return <AcademicYearView data={data} onUpdated={onUpdated} />;
    case "Course Management":
      return <CourseBranchView data={data} onUpdated={onUpdated} />;
    case "Branch Management":
      return <CourseBranchView data={data} onUpdated={onUpdated} isBranch />;
    case "Regulation Management":
      return <RegulationManagementView data={data} onUpdated={onUpdated} />;
    case "Semester Management":
      return <SemesterManagementView data={data} onUpdated={onUpdated} />;
    case "Department Academic Mapping":
      return <DepartmentMappingView data={data} />;
    case "Subject Management":
      return <SubjectManagementView data={data} onUpdated={onUpdated} />;
    case "Curriculum Management":
      return <CurriculumManagementView data={data} onUpdated={onUpdated} />;
    case "Credit Structure":
      return <CreditStructureView data={data} />;
    case "Elective Management":
      return <ElectiveManagementView data={data} onUpdated={onUpdated} />;
    case "Student Enrollment":
      return <StudentEnrollmentView data={data} onUpdated={onUpdated} />;
    case "Student Academic Mapping":
      return <StudentAcademicMappingView data={data} onUpdated={onUpdated} />;
    case "Faculty Subject Assignment":
      return <FacultyAllocationView data={data} onUpdated={onUpdated} />;
    case "Class and Section Management":
      return <ClassSectionView data={data} onUpdated={onUpdated} />;
    case "Batch Management":
      return <BatchManagementView data={data} onUpdated={onUpdated} />;
    case "Academic Calendar":
      return <AcademicCalendarView data={data} onUpdated={onUpdated} />;
    case "Academic Timetable Management":
      return <AcademicTimetableView data={data} onUpdated={onUpdated} />;
    case "Academic Progression":
      return <AcademicProgressionView data={data} onUpdated={onUpdated} />;
    case "Academic Requests":
      return <AcademicRequestsView data={data} onUpdated={onUpdated} />;
    case "Academic Notifications":
      return <AcademicNotificationsView data={data} onUpdated={onUpdated} />;
    case "Academic Reports":
      return <AcademicReportsView data={data} />;
    default:
      return null;
  }
}
