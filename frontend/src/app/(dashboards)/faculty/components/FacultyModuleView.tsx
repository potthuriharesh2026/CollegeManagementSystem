"use client";

import React from "react";
import type { FacultyRecord } from "./FacultyShared";
import {
  FacultyClassesView,
  FacultyDepartmentsView,
  FacultyProfileView,
  FacultyStudentsView,
  FacultySubjectManagementView,
} from "./FacultyFoundation";
import {
  FacultyAssignmentsView,
  FacultyCourseProgressView,
  FacultyInternalAssessmentView,
  FacultyLabMarksView,
  FacultyLessonPlansView,
  FacultyStudyMaterialsView,
} from "./FacultyTeaching";
import {
  FacultyCorrectionsView,
  FacultyExamDutiesView,
  FacultyLeaveView,
  FacultyMentoringView,
  FacultyStudentRequestsView,
} from "./FacultySupport";
import {
  FacultyNaacView,
  FacultyNotificationsView,
  FacultyReportsView,
  FacultySettingsView,
} from "./FacultyInstitutional";

export const CUSTOM_FACULTY_MODULES = new Set([
  "My Profile",
  "My Departments and Subjects",
  "Assigned Classes",
  "My Students",
  "Subject Management",
  "Assignment Management",
  "Assignment Evaluation",
  "Study Materials",
  "Lesson Plans",
  "Course Progress",
  "Internal Assessment",
  "Practical and Lab Marks",
  "Examination Duties",
  "Student Mentoring",
  "Student Requests",
  "Faculty Leave",
  "Attendance Correction Requests",
  "NAAC Reports and Evidence",
  "Reports",
  "Notifications",
  "Settings",
]);

export default function FacultyModuleView({
  active,
  data,
  onUpdated,
  navigate,
}: {
  active: string;
  data: FacultyRecord;
  onUpdated: (msg: string) => void;
  navigate: (mod: string) => void;
}) {
  switch (active) {
    case "My Profile":
      return <FacultyProfileView data={data} onUpdated={onUpdated} />;
    case "My Departments and Subjects":
      return <FacultyDepartmentsView data={data} navigate={navigate} />;
    case "Assigned Classes":
      return <FacultyClassesView data={data} navigate={navigate} />;
    case "My Students":
      return <FacultyStudentsView data={data} />;
    case "Subject Management":
      return <FacultySubjectManagementView data={data} />;
    case "Assignment Management":
    case "Assignment Evaluation":
      return <FacultyAssignmentsView data={data} onUpdated={onUpdated} />;
    case "Study Materials":
      return <FacultyStudyMaterialsView data={data} onUpdated={onUpdated} />;
    case "Lesson Plans":
      return <FacultyLessonPlansView data={data} onUpdated={onUpdated} />;
    case "Course Progress":
      return <FacultyCourseProgressView data={data} onUpdated={onUpdated} />;
    case "Internal Assessment":
      return <FacultyInternalAssessmentView data={data} onUpdated={onUpdated} />;
    case "Practical and Lab Marks":
      return <FacultyLabMarksView data={data} onUpdated={onUpdated} />;
    case "Examination Duties":
      return <FacultyExamDutiesView data={data} onUpdated={onUpdated} />;
    case "Student Mentoring":
      return <FacultyMentoringView data={data} onUpdated={onUpdated} />;
    case "Student Requests":
      return <FacultyStudentRequestsView data={data} onUpdated={onUpdated} />;
    case "Faculty Leave":
      return <FacultyLeaveView data={data} onUpdated={onUpdated} />;
    case "Attendance Correction Requests":
      return <FacultyCorrectionsView data={data} onUpdated={onUpdated} />;
    case "NAAC Reports and Evidence":
      return <FacultyNaacView data={data} onUpdated={onUpdated} />;
    case "Reports":
      return <FacultyReportsView data={data} />;
    case "Notifications":
      return <FacultyNotificationsView data={data} />;
    case "Settings":
      return <FacultySettingsView data={data} onUpdated={onUpdated} />;
    default:
      return null;
  }
}
