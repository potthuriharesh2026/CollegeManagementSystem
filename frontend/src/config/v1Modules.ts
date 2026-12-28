import type { V1ModuleSpec, V1TabSpec } from "@/components/shared/V1ResourceWorkspace";

const tabPlacementEmployers: V1TabSpec = {
  id: "employers",
  label: "Employers",
  listEndpoint: "/api/v1/placement/employers",
  createEndpoint: "/api/v1/placement/employers",
  createLabel: "Add Employer",
  createFields: [
    { name: "code", label: "Employer Code", required: true, placeholder: "EMPCODE" },
    { name: "name", label: "Company Name", required: true },
    { name: "industry", label: "Industry" },
    { name: "contact_email", label: "Contact Email" },
  ],
  columns: ["code", "name", "industry", "contact_email", "is_active"],
  rowActions: [
    {
      label: "Update",
      method: "PATCH",
      endpoint: "/api/v1/placement/employers/{id}",
      fields: [
        { name: "name", label: "Company Name" },
        { name: "industry", label: "Industry" },
        { name: "contact_email", label: "Contact Email" },
      ],
    },
  ],
};

const tabPlacementDrives = (canManage: boolean): V1TabSpec => ({
  id: "drives",
  label: "Placement Drives",
  listEndpoint: "/api/v1/placement/drives",
  ...(canManage
    ? {
        createEndpoint: "/api/v1/placement/drives",
        createLabel: "Create Drive",
        createFields: [
          { name: "employer_id", label: "Employer UUID", required: true },
          { name: "title", label: "Drive Title", required: true },
          { name: "drive_date", label: "Drive Date", type: "date", required: true },
          { name: "drive_type", label: "Drive Type", type: "select", options: ["FULL_TIME", "INTERNSHIP"], defaultValue: "FULL_TIME" },
          { name: "min_cgpa", label: "Min CGPA", type: "number", defaultValue: 7.0 },
          { name: "ctc_lpa", label: "CTC (LPA)", type: "number", defaultValue: 10.0 },
        ],
      }
    : {}),
  columns: ["title", "drive_type", "min_cgpa", "ctc_lpa", "drive_date", "is_open"],
  rowActions: [
    {
      label: "Apply",
      method: "POST",
      endpoint: "/api/v1/placement/drives/{id}/apply",
      tone: "primary",
      fields: [
        { name: "student_user_id", label: "Student User UUID", required: true },
        { name: "cgpa", label: "Current CGPA", type: "number", required: true, defaultValue: 8.5 },
      ],
    },
    ...(canManage
      ? [
          {
            label: "Update Drive",
            method: "PATCH" as const,
            endpoint: "/api/v1/placement/drives/{id}",
            fields: [
              { name: "min_cgpa", label: "Min CGPA", type: "number" as const },
              { name: "ctc_lpa", label: "CTC (LPA)", type: "number" as const },
            ],
          },
        ]
      : []),
  ],
});

const tabPlacementApps = (canManage: boolean): V1TabSpec => ({
  id: "applications",
  label: "Drive Applications",
  listEndpoint: "/api/v1/placement/applications",
  columns: ["id", "drive_id", "student_user_id", "cgpa_snapshot", "status"],
  ...(canManage
    ? {
        rowActions: [
          {
            label: "Update Status",
            method: "PATCH",
            endpoint: "/api/v1/placement/applications/{id}/status",
            fields: [
              { name: "status", label: "Status", type: "select", options: ["APPLIED", "SHORTLISTED", "SELECTED", "REJECTED"], required: true },
            ],
          },
        ],
      }
    : {}),
});

const tabPlacementOffers = (canManage: boolean): V1TabSpec => ({
  id: "offers",
  label: "Job Offers",
  listEndpoint: "/api/v1/placement/offers",
  ...(canManage
    ? {
        createEndpoint: "/api/v1/placement/offers",
        createLabel: "Issue Offer",
        createFields: [
          { name: "application_id", label: "Application UUID", required: true },
          { name: "role_title", label: "Role Title", required: true },
          { name: "ctc_lpa", label: "CTC (LPA)", type: "number", required: true },
          { name: "joining_date", label: "Joining Date", type: "date" },
        ],
      }
    : {}),
  columns: ["role_title", "ctc_lpa", "joining_date", "accepted", "accepted_at"],
  rowActions: [{ label: "Accept Offer", method: "POST", endpoint: "/api/v1/placement/offers/{id}/accept", tone: "primary" }],
});

const tabInternships: V1TabSpec = {
  id: "internships",
  label: "Internships",
  listEndpoint: "/api/v1/placement/internships",
  createEndpoint: "/api/v1/placement/internships",
  createLabel: "Log Internship",
  createFields: [
    { name: "student_user_id", label: "Student User UUID", required: true },
    { name: "employer_id", label: "Employer UUID", required: true },
    { name: "role_title", label: "Role Title", required: true },
    { name: "start_date", label: "Start Date", type: "date", required: true },
    { name: "end_date", label: "End Date", type: "date", required: true },
    { name: "stipend_monthly", label: "Monthly Stipend", type: "number" },
  ],
  columns: ["role_title", "start_date", "end_date", "stipend_monthly", "completed"],
  rowActions: [{ label: "Mark Complete", method: "POST", endpoint: "/api/v1/placement/internships/{id}/complete" }],
};

const tabTrainings = (canManage: boolean): V1TabSpec => ({
  id: "trainings",
  label: "Pre-Placement Trainings",
  listEndpoint: "/api/v1/placement/trainings",
  ...(canManage
    ? {
        createEndpoint: "/api/v1/placement/trainings",
        createLabel: "Schedule Training",
        createFields: [
          { name: "title", label: "Title", required: true },
          { name: "session_date", label: "Session Date", type: "date", required: true },
          { name: "trainer_name", label: "Trainer" },
          { name: "topics", label: "Topics" },
          { name: "attendee_count", label: "Attendees", type: "number", defaultValue: 0 },
        ],
      }
    : {}),
  columns: ["title", "trainer_name", "session_date", "attendee_count"],
});

const tabResumes: V1TabSpec = {
  id: "resumes",
  label: "Resumes & Portfolios",
  listEndpoint: "/api/v1/placement/resumes",
  createEndpoint: "/api/v1/placement/resumes",
  createLabel: "Register Resume",
  createFields: [
    { name: "student_user_id", label: "Student User UUID", required: true },
    { name: "document_id", label: "Document UUID", required: true },
    { name: "title", label: "Title", required: true, defaultValue: "Primary Resume" },
    { name: "version", label: "Version", type: "number", defaultValue: 1 },
  ],
  columns: ["title", "version", "is_default", "student_user_id"],
};

const RESEARCH_TABS: V1TabSpec[] = [
  {
    id: "grants",
    label: "Research Grants",
    listEndpoint: "/api/v1/research/grants",
    createEndpoint: "/api/v1/research/grants",
    createLabel: "Add Research Grant",
    createFields: [
      { name: "grant_code", label: "Grant Code", required: true },
      { name: "title", label: "Project Title", required: true },
      { name: "funding_agency", label: "Funding Agency", required: true },
      { name: "principal_investigator_id", label: "PI User UUID", required: true },
      { name: "sanctioned_amount", label: "Sanctioned Amount", type: "number", required: true },
      { name: "start_date", label: "Start Date", type: "date", required: true },
      { name: "end_date", label: "End Date", type: "date" },
    ],
    columns: ["grant_code", "title", "funding_agency", "sanctioned_amount", "utilized_amount", "status"],
    rowActions: [
      {
        label: "Record Utilization",
        method: "POST",
        endpoint: "/api/v1/research/grants/{id}/utilize",
        fields: [{ name: "amount", label: "Amount Used", type: "number", required: true }],
      },
    ],
  },
  {
    id: "publications",
    label: "Publications",
    listEndpoint: "/api/v1/research/publications",
    createEndpoint: "/api/v1/research/publications",
    createLabel: "Record Publication",
    createFields: [
      { name: "title", label: "Paper Title", required: true },
      { name: "journal_or_conference", label: "Journal / Conference", required: true },
      { name: "publication_year", label: "Year", type: "number", required: true, defaultValue: 2026 },
      { name: "lead_author_id", label: "Lead Author UUID", required: true },
      { name: "indexing", label: "Indexing", placeholder: "SCOPUS / SCI / IEEE" },
      { name: "doi", label: "DOI" },
    ],
    columns: ["title", "journal_or_conference", "indexing", "publication_year", "doi"],
  },
  {
    id: "patents",
    label: "Patents",
    listEndpoint: "/api/v1/research/patents",
    createEndpoint: "/api/v1/research/patents",
    createLabel: "File Patent",
    createFields: [
      { name: "application_number", label: "Application No.", required: true },
      { name: "title", label: "Patent Title", required: true },
      { name: "inventors", label: "Inventors (comma-separated or JSON)", type: "json", required: true },
      { name: "filing_date", label: "Filing Date", type: "date", required: true },
    ],
    columns: ["application_number", "title", "filing_date", "status"],
    rowActions: [
      {
        label: "Update Status",
        method: "PATCH",
        endpoint: "/api/v1/research/patents/{id}",
        fields: [{ name: "status", label: "Status", type: "select", options: ["FILED", "PUBLISHED", "GRANTED"], required: true }],
      },
    ],
  },
  {
    id: "phd",
    label: "PhD Scholars",
    listEndpoint: "/api/v1/research/phd-scholars",
    createEndpoint: "/api/v1/research/phd-scholars",
    createLabel: "Register PhD Scholar",
    createFields: [
      { name: "scholar_user_id", label: "Scholar User UUID", required: true },
      { name: "supervisor_user_id", label: "Supervisor User UUID", required: true },
      { name: "registration_number", label: "Registration No.", required: true },
      { name: "research_topic", label: "Research Topic", required: true },
    ],
    columns: ["registration_number", "research_topic", "stage"],
    rowActions: [
      {
        label: "Advance Stage",
        method: "PATCH",
        endpoint: "/api/v1/research/phd-scholars/{id}/stage",
        fields: [{ name: "stage", label: "Stage", type: "select", options: ["COURSEWORK", "SYNOPSIS", "THESIS_SUBMITTED", "DEFENDED", "AWARDED"], required: true }],
      },
    ],
  },
  {
    id: "research-projects",
    label: "Research Projects",
    listEndpoint: "/api/v1/research/projects",
    createEndpoint: "/api/v1/research/projects",
    createLabel: "Register Project",
    createFields: [
      { name: "project_code", label: "Project Code", required: true },
      { name: "title", label: "Title", required: true },
      { name: "principal_investigator_id", label: "PI User UUID", required: true },
      { name: "start_date", label: "Start Date", type: "date", required: true },
      { name: "end_date", label: "End Date", type: "date" },
    ],
    columns: ["project_code", "title", "principal_investigator_id", "status"],
  },
];

const GRADUATION_TABS = (canManage: boolean): V1TabSpec[] => [
  {
    id: "clearances",
    label: "No-Dues Clearances",
    listEndpoint: "/api/v1/graduation/clearances",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/graduation/clearances",
          createLabel: "Update Clearance",
          createFields: [
            { name: "student_user_id", label: "Student User UUID", required: true },
            { name: "library_cleared", label: "Library Cleared", type: "boolean", defaultValue: true },
            { name: "hostel_cleared", label: "Hostel Cleared", type: "boolean", defaultValue: true },
            { name: "finance_cleared", label: "Finance Cleared", type: "boolean", defaultValue: true },
            { name: "lab_cleared", label: "Lab Cleared", type: "boolean", defaultValue: true },
          ],
        }
      : {}),
    columns: ["student_user_id", "library_cleared", "hostel_cleared", "finance_cleared", "lab_cleared", "all_cleared"],
    rowActions: [{ label: "Sync Clearance", method: "POST", endpoint: "/api/v1/graduation/clearances/{row.student_user_id}/sync" }],
  },
  {
    id: "convocations",
    label: "Convocations",
    listEndpoint: "/api/v1/graduation/convocations",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/graduation/convocations",
          createLabel: "Schedule Convocation",
          createFields: [
            { name: "code", label: "Code", required: true },
            { name: "name", label: "Event Name", required: true },
            { name: "ceremony_date", label: "Ceremony Date", type: "date", required: true },
            { name: "venue", label: "Venue" },
          ],
        }
      : {}),
    columns: ["code", "name", "ceremony_date", "venue"],
  },
  {
    id: "certificates",
    label: "Degree Certificates",
    listEndpoint: "/api/v1/graduation/certificates",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/graduation/certificates",
          createLabel: "Issue Certificate",
          createFields: [
            { name: "student_user_id", label: "Student User UUID", required: true },
            { name: "programme_name", label: "Programme", required: true },
            { name: "cgpa", label: "CGPA", type: "number", required: true },
            { name: "award_class", label: "Award Class", defaultValue: "First Class with Distinction" },
          ],
        }
      : {}),
    columns: ["certificate_number", "verification_code", "programme_name", "cgpa", "award_class", "revoked"],
    ...(canManage
      ? {
          rowActions: [{ label: "Revoke", method: "POST", endpoint: "/api/v1/graduation/certificates/{id}/revoke" }],
        }
      : {}),
  },
  {
    id: "grad-applications",
    label: "Graduation Applications",
    listEndpoint: "/api/v1/graduation/applications",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/graduation/applications",
          createLabel: "Submit Graduation Application",
          createFields: [
            { name: "student_user_id", label: "Student User UUID", required: true },
            { name: "programme_id", label: "Programme UUID", required: true },
            { name: "credit_check_passed", label: "Credit Check Passed", type: "boolean", defaultValue: true },
            { name: "remarks", label: "Remarks" },
          ],
        }
      : {}),
    columns: ["student_user_id", "programme_id", "credit_check_passed", "clearance_passed", "status"],
  },
];

const ALUMNI_TABS = (canManage: boolean): V1TabSpec[] => [
  {
    id: "profiles",
    label: "Alumni Directory",
    listEndpoint: "/api/v1/alumni/profiles",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/alumni/profiles",
          createLabel: "Add Alumni Profile",
          createFields: [
            { name: "full_name", label: "Full Name", required: true },
            { name: "email", label: "Email", required: true },
            { name: "graduation_year", label: "Graduation Year", type: "number", required: true },
            { name: "programme_name", label: "Programme", required: true },
            { name: "current_company", label: "Current Company" },
            { name: "designation", label: "Designation" },
          ],
        }
      : {}),
    columns: ["full_name", "graduation_year", "programme_name", "current_company", "designation", "willing_to_mentor"],
    ...(canManage
      ? {
          rowActions: [
            {
              label: "Update Profile",
              method: "PATCH",
              endpoint: "/api/v1/alumni/profiles/{id}",
              fields: [
                { name: "current_company", label: "Current Company" },
                { name: "designation", label: "Designation" },
              ],
            },
          ],
        }
      : {}),
  },
  {
    id: "events",
    label: "Alumni Events",
    listEndpoint: "/api/v1/alumni/events",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/alumni/events",
          createLabel: "Create Alumni Event",
          createFields: [
            { name: "title", label: "Event Title", required: true },
            { name: "event_date", label: "Date", type: "date", required: true },
            { name: "location", label: "Location" },
          ],
        }
      : {}),
    columns: ["title", "event_date", "location", "rsvp_count"],
    rowActions: [{ label: "RSVP", method: "POST", endpoint: "/api/v1/alumni/events/{id}/rsvp", tone: "primary" }],
  },
  {
    id: "mentorships",
    label: "Mentorships",
    listEndpoint: "/api/v1/alumni/mentorships",
    createEndpoint: "/api/v1/alumni/mentorships",
    createLabel: "Request Mentorship",
    createFields: [
      { name: "alumni_id", label: "Alumni Profile UUID", required: true },
      { name: "student_user_id", label: "Student User UUID", required: true },
      { name: "topic", label: "Mentorship Topic", required: true },
    ],
    columns: ["topic", "status", "alumni_id", "student_user_id"],
  },
  {
    id: "donations",
    label: "Donations",
    listEndpoint: "/api/v1/alumni/donations",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/alumni/donations",
          createLabel: "Record Donation",
          createFields: [
            { name: "alumni_id", label: "Alumni Profile UUID", required: true },
            { name: "amount", label: "Amount", type: "number", required: true },
            { name: "purpose", label: "Purpose" },
          ],
        }
      : {}),
    columns: ["receipt_reference", "amount", "purpose", "donated_at"],
  },
  {
    id: "alumni-referrals",
    label: "Job Referrals",
    listEndpoint: "/api/v1/alumni/referrals",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/alumni/referrals",
          createLabel: "Post Job Referral",
          createFields: [
            { name: "alumni_id", label: "Alumni Profile UUID", required: true },
            { name: "company_name", label: "Company Name", required: true },
            { name: "role_title", label: "Role Title", required: true },
            { name: "application_url", label: "Application URL" },
            { name: "notes", label: "Notes" },
          ],
        }
      : {}),
    columns: ["company_name", "role_title", "application_url", "is_open"],
  },
];

const ADMISSIONS_TABS: V1TabSpec[] = [
  {
    id: "cycles",
    label: "Admission Cycles",
    listEndpoint: "/api/v1/admission/cycles",
    createEndpoint: "/api/v1/admission/cycles",
    createLabel: "Open Admission Cycle",
    createFields: [
      { name: "code", label: "Cycle Code", required: true },
      { name: "name", label: "Cycle Name", required: true },
      { name: "start_date", label: "Start Date", type: "date", required: true },
      { name: "end_date", label: "End Date", type: "date", required: true },
    ],
    columns: ["code", "name", "start_date", "end_date", "is_active"],
    rowActions: [
      {
        label: "Update Cycle",
        method: "PATCH",
        endpoint: "/api/v1/admission/cycles/{id}",
        fields: [{ name: "name", label: "Cycle Name" }],
      },
    ],
  },
  {
    id: "enquiries",
    label: "Enquiries",
    listEndpoint: "/api/v1/admission/enquiries",
    createEndpoint: "/api/v1/admission/enquiries",
    createLabel: "Log Enquiry",
    createFields: [
      { name: "cycle_id", label: "Cycle UUID", required: true },
      { name: "applicant_name", label: "Applicant Name", required: true },
      { name: "email", label: "Email", required: true },
      { name: "phone", label: "Phone" },
      { name: "source", label: "Source", defaultValue: "WEBSITE" },
    ],
    columns: ["applicant_name", "email", "phone", "source", "status"],
    rowActions: [
      {
        label: "Convert to App",
        method: "POST",
        endpoint: "/api/v1/admission/enquiries/{id}/convert",
        tone: "primary",
        fields: [{ name: "programme_id", label: "Programme UUID" }, { name: "qualifying_score", label: "Qualifying Score", type: "number" }],
      },
      {
        label: "Update Note",
        method: "PATCH",
        endpoint: "/api/v1/admission/enquiries/{id}",
        fields: [
          { name: "status", label: "Status", type: "select", options: ["NEW", "CONTACTED", "CONVERTED", "LOST"] },
          { name: "notes", label: "Notes" },
        ],
      },
    ],
  },
  {
    id: "applications",
    label: "Applications",
    listEndpoint: "/api/v1/admission/applications",
    createEndpoint: "/api/v1/admission/applications",
    createLabel: "Create Application",
    createFields: [
      { name: "cycle_id", label: "Cycle UUID", required: true },
      { name: "programme_id", label: "Programme UUID", required: true },
      { name: "applicant_name", label: "Applicant Name", required: true },
      { name: "email", label: "Email", required: true },
      { name: "qualifying_score", label: "Qualifying Score", type: "number" },
    ],
    columns: ["application_number", "applicant_name", "email", "qualifying_score", "entrance_score", "status"],
    rowActions: [
      {
        label: "Record Entrance Score",
        method: "POST",
        endpoint: "/api/v1/admission/applications/{id}/entrance-score",
        fields: [
          { name: "exam_name", label: "Exam Name", required: true },
          { name: "roll_number", label: "Roll No.", required: true },
          { name: "score", label: "Score", type: "number", required: true },
          { name: "exam_date", label: "Exam Date", type: "date", required: true },
        ],
      },
      {
        label: "Verify Document",
        method: "POST",
        endpoint: "/api/v1/admission/applications/{id}/verify",
        fields: [
          { name: "document_id", label: "Document UUID", required: true },
          { name: "document_type", label: "Document Type", required: true },
          { name: "status", label: "Status", type: "select", options: ["VERIFIED", "REJECTED"], defaultValue: "VERIFIED" },
        ],
      },
      {
        label: "Issue Offer",
        method: "POST",
        endpoint: "/api/v1/admission/applications/{id}/offer",
        body: {},
      },
      {
        label: "Enrol Student",
        method: "POST",
        endpoint: "/api/v1/admission/applications/{id}/enrol",
        tone: "primary",
        fields: [{ name: "admission_year", label: "Admission Year", type: "number", required: true, defaultValue: 2026 }],
      },
    ],
  },
  {
    id: "adm-students",
    label: "Enrolled Students",
    listEndpoint: "/api/v1/admission/students",
    createEndpoint: "/api/v1/admission/students/promote",
    createLabel: "Batch Promote Students",
    createFields: [
      { name: "programme_id", label: "Programme UUID", required: true },
      { name: "from_semester", label: "From Semester", type: "number", required: true },
      { name: "to_semester", label: "To Semester", type: "number", required: true },
    ],
    columns: ["admission_number", "roll_number", "full_name", "email", "current_semester", "status"],
    rowActions: [
      {
        label: "Update Student",
        method: "PATCH",
        endpoint: "/api/v1/admission/students/{id}",
        fields: [
          { name: "roll_number", label: "Roll No." },
          { name: "current_semester", label: "Semester", type: "number" },
        ],
      },
      {
        label: "Add Guardian",
        method: "POST",
        endpoint: "/api/v1/admission/students/{id}/guardians",
        fields: [
          { name: "name", label: "Guardian Name", required: true },
          { name: "relation", label: "Relation", required: true },
          { name: "phone", label: "Phone", required: true },
        ],
      },
      {
        label: "Withdraw",
        method: "POST",
        endpoint: "/api/v1/admission/students/{id}/withdraw",
        tone: "danger",
        fields: [
          { name: "effective_date", label: "Effective Date", type: "date", required: true },
          { name: "reason", label: "Reason", required: true },
        ],
      },
      {
        label: "Transfer",
        method: "POST",
        endpoint: "/api/v1/admission/students/{id}/transfer",
        fields: [
          { name: "effective_date", label: "Effective Date", type: "date", required: true },
          { name: "target_institution_name", label: "Target Institution" },
          { name: "reason", label: "Reason" },
        ],
      },
      {
        label: "Readmit",
        method: "POST",
        endpoint: "/api/v1/admission/students/{id}/readmit",
        fields: [
          { name: "effective_date", label: "Effective Date", type: "date", required: true },
          { name: "reason", label: "Reason" },
        ],
      },
    ],
  },
  {
    id: "adm-batches",
    label: "Student Batches",
    listEndpoint: "/api/v1/admission/batches",
    createEndpoint: "/api/v1/admission/batches",
    createLabel: "Create Batch",
    createFields: [
      { name: "programme_id", label: "Programme UUID", required: true },
      { name: "academic_year_code", label: "Academic Year", required: true, defaultValue: "2026-27" },
      { name: "section", label: "Section", defaultValue: "A" },
      { name: "semester_number", label: "Semester", type: "number", defaultValue: 1 },
      { name: "capacity", label: "Capacity", type: "number", defaultValue: 60 },
    ],
    columns: ["academic_year_code", "section", "semester_number", "capacity", "programme_id"],
  },
  {
    id: "seat-matrix",
    label: "Seat Matrix",
    listEndpoint: "/api/v1/admission/seat-matrix",
    createEndpoint: "/api/v1/admission/seat-matrix",
    createMethod: "PUT",
    createLabel: "Upsert Seat Matrix",
    createFields: [
      { name: "cycle_id", label: "Cycle UUID", required: true },
      { name: "programme_id", label: "Programme UUID", required: true },
      { name: "category", label: "Category", defaultValue: "GENERAL" },
      { name: "total_seats", label: "Total Seats", type: "number", defaultValue: 60 },
    ],
    columns: ["cycle_id", "programme_id", "category", "total_seats", "filled_seats"],
  },
  {
    id: "merit-list",
    label: "Merit List",
    listEndpoint: "/api/academic-admin/merit-list",
    createEndpoint: "/api/v1/admission/merit-list",
    createLabel: "Generate Merit List",
    createFields: [
      { name: "cycle_id", label: "Cycle UUID", required: true },
      { name: "programme_id", label: "Programme UUID", required: true },
      { name: "top_n", label: "Top N", type: "number", defaultValue: 60 },
    ],
    columns: ["application_number", "applicant_name", "merit_rank", "qualifying_score", "entrance_score", "status"],
  },
  {
    id: "offers",
    label: "Admission Offers",
    listEndpoint: "/api/v1/admission/offers",
    columns: ["offer_number", "status", "offered_at", "expires_at"],
    rowActions: [
      {
        label: "Respond",
        method: "POST",
        endpoint: "/api/v1/admission/offers/{id}/respond",
        fields: [{ name: "decision", label: "Decision", type: "select", options: ["ACCEPTED", "DECLINED"], required: true }],
      },
    ],
  },
];

const STUDENT_DEV_TABS = (canManage: boolean): V1TabSpec[] => [
  {
    id: "welfare",
    label: "Welfare & Scholarships",
    listEndpoint: "/api/v1/student-dev/welfare",
    createEndpoint: "/api/v1/student-dev/welfare",
    createLabel: "Apply Welfare / Scholarship",
    createFields: [
      { name: "student_user_id", label: "Student User UUID", required: true },
      { name: "scheme_name", label: "Scheme Name", required: true },
      { name: "amount_requested", label: "Amount Requested", type: "number", required: true },
    ],
    columns: ["scheme_name", "amount_requested", "status", "student_user_id"],
    ...(canManage
      ? {
          rowActions: [
            { label: "Approve", method: "POST", endpoint: "/api/v1/student-dev/welfare/{id}/approve", tone: "primary" },
            { label: "Disburse", method: "POST", endpoint: "/api/v1/student-dev/welfare/{id}/disburse" },
          ],
        }
      : {}),
  },
  {
    id: "grievances",
    label: "Grievances",
    listEndpoint: "/api/v1/student-dev/grievances",
    createEndpoint: "/api/v1/student-dev/grievances",
    createLabel: "Submit Grievance",
    createFields: [
      { name: "subject", label: "Subject", required: true },
      { name: "description", label: "Description", required: true },
      { name: "category", label: "Category", type: "select", options: ["ACADEMIC", "HOSTEL", "TRANSPORT", "FINANCE", "GENERAL"], defaultValue: "GENERAL" },
    ],
    columns: ["ticket_number", "category", "subject", "status"],
    ...(canManage
      ? {
          rowActions: [
            {
              label: "Resolve",
              method: "POST",
              endpoint: "/api/v1/student-dev/grievances/{id}/resolve",
              tone: "primary",
              fields: [{ name: "resolution_notes", label: "Resolution Notes", required: true }],
            },
          ],
        }
      : {}),
  },
  {
    id: "mentoring",
    label: "Mentoring Logs",
    listEndpoint: "/api/v1/student-dev/mentoring",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/student-dev/mentoring",
          createLabel: "Add Mentoring Log",
          createFields: [
            { name: "mentor_user_id", label: "Mentor UUID", required: true },
            { name: "student_user_id", label: "Student UUID", required: true },
            { name: "meeting_date", label: "Meeting Date", type: "date", required: true },
            { name: "summary", label: "Summary", required: true },
            { name: "action_items", label: "Action Items" },
          ],
        }
      : {}),
    columns: ["meeting_date", "summary", "action_items"],
  },
  {
    id: "counselling",
    label: "Counselling",
    listEndpoint: "/api/v1/student-dev/counselling",
    createEndpoint: "/api/v1/student-dev/counselling",
    createLabel: "Schedule Counselling",
    createFields: [
      { name: "student_user_id", label: "Student UUID", required: true },
      { name: "counsellor_user_id", label: "Counsellor UUID", required: true },
      { name: "scheduled_at", label: "Scheduled At", type: "datetime-local", required: true },
      { name: "topic", label: "Topic", required: true },
    ],
    columns: ["topic", "scheduled_at", "status"],
    rowActions: [
      {
        label: "Update Session",
        method: "PATCH",
        endpoint: "/api/v1/student-dev/counselling/{id}",
        fields: [
          { name: "status", label: "Status", type: "select", options: ["SCHEDULED", "COMPLETED", "CANCELLED"] },
          { name: "confidential_notes", label: "Notes" },
        ],
      },
    ],
  },
  {
    id: "anti-ragging",
    label: "Anti-Ragging",
    listEndpoint: "/api/v1/student-dev/anti-ragging",
    createEndpoint: "/api/v1/student-dev/anti-ragging",
    createLabel: "Report Anti-Ragging Incident",
    createFields: [
      { name: "location", label: "Location", required: true },
      { name: "incident_date", label: "Incident Date", type: "date", required: true },
      { name: "description", label: "Description", required: true },
      { name: "severity", label: "Severity", type: "select", options: ["LOW", "MEDIUM", "HIGH", "CRITICAL"], defaultValue: "MEDIUM" },
    ],
    columns: ["incident_number", "location", "incident_date", "severity", "status"],
    ...(canManage
      ? {
          rowActions: [
            {
              label: "Update Incident",
              method: "PATCH",
              endpoint: "/api/v1/student-dev/anti-ragging/{id}",
              fields: [
                { name: "status", label: "Status", type: "select", options: ["REPORTED", "INVESTIGATING", "RESOLVED"], required: true },
                { name: "committee_action", label: "Committee Action" },
              ],
            },
          ],
        }
      : {}),
  },
  {
    id: "discipline",
    label: "Disciplinary Records",
    listEndpoint: "/api/v1/student-dev/discipline",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/student-dev/discipline",
          createLabel: "Log Disciplinary Action",
          createFields: [
            { name: "student_user_id", label: "Student User UUID", required: true },
            { name: "incident_summary", label: "Incident Summary", required: true },
            { name: "action_taken", label: "Action Taken", required: true },
            { name: "penalty_type", label: "Penalty Type", defaultValue: "WARNING" },
          ],
        }
      : {}),
    columns: ["student_user_id", "penalty_type", "action_taken", "incident_summary", "issued_at"],
  },
  {
    id: "surveys",
    label: "Feedback Surveys",
    listEndpoint: "/api/v1/student-dev/surveys",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/student-dev/surveys",
          createLabel: "Create Survey",
          createFields: [
            { name: "title", label: "Survey Title", required: true },
            { name: "questions", label: "Questions (JSON array or comma-separated)", type: "json", required: true },
          ],
        }
      : {}),
    columns: ["title", "is_active"],
    rowActions: [
      {
        label: "Submit Response",
        method: "POST",
        endpoint: "/api/v1/student-dev/surveys/{id}/respond",
        fields: [{ name: "answers", label: "Answers (JSON)", type: "json", defaultValue: "{\"rating\": 5}" }],
      },
    ],
  },
];

const HR_RECRUITMENT_TABS = (canManage: boolean): V1TabSpec[] => [
  {
    id: "employees",
    label: "Employees",
    listEndpoint: "/api/v1/hr/employees",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/employees",
          createLabel: "Onboard Employee",
          createFields: [
            { name: "employee_code", label: "Employee Code", required: true },
            { name: "full_name", label: "Full Name", required: true },
            { name: "email", label: "Email", required: true },
            { name: "designation", label: "Designation", required: true },
            { name: "date_of_joining", label: "Date of Joining", type: "date", required: true },
            { name: "base_salary", label: "Base Salary", type: "number", required: true },
          ],
        }
      : {}),
    columns: ["employee_code", "full_name", "designation", "employment_type", "base_salary", "status"],
    ...(canManage
      ? {
          rowActions: [
            {
              label: "Update Employee",
              method: "PATCH",
              endpoint: "/api/v1/hr/employees/{id}",
              fields: [
                { name: "designation", label: "Designation" },
                { name: "base_salary", label: "Base Salary", type: "number" },
              ],
            },
          ],
        }
      : {}),
  },
  {
    id: "postings",
    label: "Job Postings",
    listEndpoint: "/api/v1/hr/recruitment/postings",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/recruitment/postings",
          createLabel: "Create Job Posting",
          createFields: [
            { name: "code", label: "Job Code", required: true },
            { name: "title", label: "Title", required: true },
            { name: "vacancies", label: "Vacancies", type: "number", defaultValue: 1 },
          ],
          rowActions: [
            {
              label: "Update Posting",
              method: "PATCH",
              endpoint: "/api/v1/hr/recruitment/postings/{id}",
              fields: [
                { name: "title", label: "Title" },
                { name: "vacancies", label: "Vacancies", type: "number" },
                { name: "status", label: "Status", type: "select", options: ["OPEN", "CLOSED", "FILLED"] },
              ],
            },
          ],
        }
      : {}),
    columns: ["code", "title", "employment_type", "vacancies", "status"],
  },
  {
    id: "candidates",
    label: "Applicants",
    listEndpoint: "/api/v1/hr/recruitment/applications",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/recruitment/applications",
          createLabel: "Add Applicant",
          createFields: [
            { name: "posting_id", label: "Posting UUID", required: true },
            { name: "candidate_name", label: "Candidate Name", required: true },
            { name: "candidate_email", label: "Candidate Email", required: true },
            { name: "phone", label: "Phone" },
          ],
          rowActions: [
            {
              label: "Update Stage",
              method: "PATCH",
              endpoint: "/api/v1/hr/recruitment/applications/{id}/stage",
              fields: [{ name: "status", label: "Stage", type: "select", options: ["SHORTLISTED", "INTERVIEW", "OFFERED", "REJECTED"], required: true }],
            },
            {
              label: "Hire",
              method: "POST",
              endpoint: "/api/v1/hr/recruitment/applications/{id}/hire",
              tone: "primary",
              fields: [
                { name: "employee_code", label: "Employee Code", required: true },
                { name: "designation", label: "Designation", required: true },
                { name: "date_of_joining", label: "Date of Joining", type: "date", required: true },
                { name: "base_salary", label: "Base Salary", type: "number", required: true },
              ],
            },
          ],
        }
      : {}),
    columns: ["candidate_name", "candidate_email", "phone", "status"],
  },
  {
    id: "attendance",
    label: "Staff Attendance",
    listEndpoint: "/api/v1/hr/attendance",
    columns: ["employee_id", "attendance_date", "status", "check_in_at", "check_out_at"],
    rowActions: [{ label: "Check Out", method: "POST", endpoint: "/api/v1/hr/attendance/{id}/checkout" }],
  },
  {
    id: "leave-types",
    label: "Leave Policies",
    listEndpoint: "/api/v1/hr/leave-types",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/leave-types",
          createLabel: "Add Leave Type",
          createFields: [
            { name: "code", label: "Code", required: true },
            { name: "name", label: "Name", required: true },
            { name: "annual_quota_days", label: "Annual Quota", type: "number", defaultValue: 12 },
          ],
        }
      : {}),
    columns: ["code", "name", "annual_quota_days", "is_paid"],
  },
  {
    id: "leave-requests",
    label: "HR Leave Requests",
    listEndpoint: "/api/v1/hr/leave-requests",
    createEndpoint: "/api/v1/hr/leave-requests",
    createLabel: "Apply HR Leave",
    createFields: [
      { name: "employee_id", label: "Employee UUID", required: true },
      { name: "leave_type_id", label: "Leave Type UUID", required: true },
      { name: "start_date", label: "Start Date", type: "date", required: true },
      { name: "end_date", label: "End Date", type: "date", required: true },
      { name: "reason", label: "Reason" },
    ],
    columns: ["employee_id", "start_date", "end_date", "days_count", "status", "reason"],
    rowActions: [
      ...(canManage
        ? [
            {
              label: "Decide Leave",
              method: "POST" as const,
              endpoint: "/api/v1/hr/leave-requests/{id}/decide",
              tone: "primary" as const,
              fields: [{ name: "decision", label: "Decision", type: "select" as const, options: ["APPROVED", "REJECTED"], required: true }],
            },
          ]
        : []),
      { label: "Cancel", method: "POST", endpoint: "/api/v1/hr/leave-requests/{id}/cancel" },
    ],
  },
  {
    id: "leave-balances",
    label: "Leave Balances",
    listEndpoint: "/api/v1/hr/leave-balances",
    columns: ["employee_id", "leave_type_id", "year", "allocated_days", "used_days"],
  },
  {
    id: "payroll-runs",
    label: "Payroll Runs",
    listEndpoint: "/api/v1/hr/payroll/runs",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/payroll/runs",
          createLabel: "Generate Payroll Run",
          createFields: [
            { name: "year", label: "Year", type: "number", required: true, defaultValue: 2026 },
            { name: "month", label: "Month (1-12)", type: "number", required: true, defaultValue: 12 },
          ],
          rowActions: [{ label: "Mark Paid", method: "POST", endpoint: "/api/v1/hr/payroll/runs/{id}/mark-paid", tone: "primary" }],
        }
      : {}),
    columns: ["year", "month", "total_gross", "total_net", "status"],
  },
  {
    id: "payslips",
    label: "Payslips",
    listEndpoint: "/api/v1/hr/payroll/payslips",
    columns: ["employee_id", "basic_pay", "allowances", "deductions", "net_pay", "payable_days"],
  },
  {
    id: "reviews",
    label: "Performance Reviews",
    listEndpoint: "/api/v1/hr/reviews",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/reviews",
          createLabel: "Create Review",
          createFields: [
            { name: "employee_id", label: "Employee UUID", required: true },
            { name: "review_period", label: "Period", required: true, defaultValue: "2026-H2" },
            { name: "rating", label: "Rating (1-5)", type: "number", required: true, defaultValue: 4 },
            { name: "goals_summary", label: "Goals Summary" },
          ],
        }
      : {}),
    columns: ["employee_id", "review_period", "rating", "goals_summary"],
  },
  {
    id: "exits",
    label: "Resignations / Exits",
    listEndpoint: "/api/v1/hr/exits",
    columns: ["employee_id", "resignation_date", "last_working_date", "status"],
    ...(canManage ? { rowActions: [{ label: "Complete Exit", method: "POST", endpoint: "/api/v1/hr/exits/{id}/complete" }] } : {}),
  },
  {
    id: "emp-documents",
    label: "Employee Documents",
    listEndpoint: "/api/v1/hr/employee-documents",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/hr/employee-documents",
          createLabel: "Link Document",
          createFields: [
            { name: "employee_id", label: "Employee UUID", required: true },
            { name: "document_id", label: "Document UUID", required: true },
            { name: "document_type", label: "Document Type", required: true },
          ],
        }
      : {}),
    columns: ["employee_id", "document_type", "verified", "document_id"],
  },
];

const TEACHING_RESOURCES_TABS = (canManage: boolean): V1TabSpec[] => [
  {
    id: "materials",
    label: "Study Materials",
    listEndpoint: "/api/v1/teaching/materials",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/materials",
          createLabel: "Publish Material",
          createFields: [
            { name: "course_offering_id", label: "Course Offering UUID", required: true },
            { name: "title", label: "Title", required: true },
            { name: "description", label: "Description" },
            { name: "external_url", label: "External URL" },
          ],
          rowActions: [{ label: "Delete", method: "DELETE", endpoint: "/api/v1/teaching/materials/{id}", tone: "danger" }],
        }
      : {}),
    columns: ["title", "description", "external_url", "created_at"],
  },
  {
    id: "quizzes",
    label: "Quizzes",
    listEndpoint: "/api/v1/teaching/quizzes",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/quizzes",
          createLabel: "Create Quiz",
          createFields: [
            { name: "course_offering_id", label: "Course Offering UUID", required: true },
            { name: "title", label: "Quiz Title", required: true },
            { name: "duration_minutes", label: "Duration (min)", type: "number", defaultValue: 20 },
            { name: "max_marks", label: "Max Marks", type: "number", defaultValue: 20 },
            { name: "questions", label: "Questions JSON", type: "json", required: true, defaultValue: "[{\"q\":\"Question 1\"}]" },
          ],
        }
      : {}),
    columns: ["title", "duration_minutes", "max_marks"],
    rowActions: [
      {
        label: "Submit Attempt",
        method: "POST",
        endpoint: "/api/v1/teaching/quizzes/{id}/attempt",
        tone: "primary",
        fields: [{ name: "answers", label: "Answers JSON", type: "json", defaultValue: "{\"0\":0}" }],
      },
    ],
  },
  {
    id: "progress",
    label: "Syllabus Progress",
    listEndpoint: "/api/teaching/progress",
    columns: ["course_code", "course_title", "sessions_conducted", "assignments_count", "materials_count", "quizzes_count"],
  },
  {
    id: "feedback",
    label: "Course Feedback",
    listEndpoint: "/api/teaching/feedback",
    createEndpoint: "/api/v1/teaching/feedback",
    createLabel: "Submit Feedback",
    createFields: [
      { name: "course_offering_id", label: "Course Offering UUID", required: true },
      { name: "rating", label: "Rating (1-5)", type: "number", required: true, defaultValue: 5 },
      { name: "comments", label: "Comments" },
    ],
    columns: ["course_offering_id", "rating", "comments"],
  },
  {
    id: "classrooms",
    label: "Classrooms",
    listEndpoint: "/api/v1/teaching/classrooms",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/classrooms",
          createLabel: "Add Classroom",
          createFields: [
            { name: "code", label: "Code", required: true },
            { name: "name", label: "Name", required: true },
            { name: "building", label: "Building" },
            { name: "capacity", label: "Capacity", type: "number", defaultValue: 60 },
          ],
          rowActions: [
            {
              label: "Update Room",
              method: "PATCH",
              endpoint: "/api/v1/teaching/classrooms/{id}",
              fields: [{ name: "name", label: "Name" }, { name: "capacity", label: "Capacity", type: "number" }],
            },
          ],
        }
      : {}),
    columns: ["code", "name", "building", "room_type", "capacity", "is_active"],
  },
  {
    id: "tl-assignments",
    label: "Assignments (v1)",
    listEndpoint: "/api/v1/teaching/assignments",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/assignments",
          createLabel: "Create Assignment",
          createFields: [
            { name: "course_offering_id", label: "Course Offering UUID", required: true },
            { name: "title", label: "Title", required: true },
            { name: "due_at", label: "Due At", type: "datetime-local", required: true },
            { name: "max_marks", label: "Max Marks", type: "number", defaultValue: 20 },
          ],
        }
      : {}),
    columns: ["title", "due_at", "max_marks", "instructions"],
    rowActions: [
      {
        label: "Submit Work",
        method: "POST",
        endpoint: "/api/v1/teaching/assignments/{id}/submit",
        tone: "primary",
        fields: [{ name: "submission_text", label: "Submission Text" }],
      },
    ],
  },
  {
    id: "tl-sessions",
    label: "Class Sessions",
    listEndpoint: "/api/v1/teaching/sessions",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/sessions",
          createLabel: "Log Class Session",
          createFields: [
            { name: "course_offering_id", label: "Course Offering UUID", required: true },
            { name: "session_date", label: "Date", type: "date", required: true },
            { name: "topic", label: "Topic", required: true },
          ],
        }
      : {}),
    columns: ["session_date", "topic", "course_offering_id"],
  },
  {
    id: "timetable-slots",
    label: "Timetable Slots",
    listEndpoint: "/api/v1/teaching/timetable-slots",
    ...(canManage
      ? {
          createEndpoint: "/api/v1/teaching/timetable-slots",
          createLabel: "Add Timetable Slot",
          createFields: [
            { name: "course_offering_id", label: "Course Offering UUID", required: true },
            { name: "day_of_week", label: "Day (1-7)", type: "number", required: true, defaultValue: 1 },
            { name: "start_time", label: "Start Time (HH:MM:SS)", required: true, defaultValue: "09:00:00" },
            { name: "end_time", label: "End Time (HH:MM:SS)", required: true, defaultValue: "10:00:00" },
          ],
          rowActions: [{ label: "Delete Slot", method: "DELETE", endpoint: "/api/v1/teaching/timetable-slots/{id}", tone: "danger" }],
        }
      : {}),
    columns: ["day_of_week", "start_time", "end_time", "course_offering_id"],
  },
];

const CAMPUS_OPS_EXTRA_TABS: V1TabSpec[] = [
  {
    id: "facilities",
    label: "Facilities",
    listEndpoint: "/api/v1/campus-ops/facilities",
    createEndpoint: "/api/v1/campus-ops/facilities",
    createLabel: "Add Facility",
    createFields: [
      { name: "code", label: "Code", required: true },
      { name: "name", label: "Name", required: true },
      { name: "facility_type", label: "Type", type: "select", options: ["AUDITORIUM", "SEMINAR_HALL", "LAB", "GROUND"], defaultValue: "SEMINAR_HALL" },
      { name: "capacity", label: "Capacity", type: "number", defaultValue: 100 },
    ],
    columns: ["code", "name", "facility_type", "capacity", "is_active"],
    rowActions: [
      {
        label: "Update",
        method: "PATCH",
        endpoint: "/api/v1/campus-ops/facilities/{id}",
        fields: [{ name: "name", label: "Name" }, { name: "capacity", label: "Capacity", type: "number" }],
      },
    ],
  },
  {
    id: "bookings",
    label: "Facility Bookings",
    listEndpoint: "/api/v1/campus-ops/bookings",
    createEndpoint: "/api/v1/campus-ops/bookings",
    createLabel: "Book Facility",
    createFields: [
      { name: "facility_id", label: "Facility UUID", required: true },
      { name: "purpose", label: "Purpose", required: true },
      { name: "start_at", label: "Start Time", type: "datetime-local", required: true },
      { name: "end_at", label: "End Time", type: "datetime-local", required: true },
    ],
    columns: ["purpose", "start_at", "end_at", "status"],
    rowActions: [{ label: "Cancel", method: "POST", endpoint: "/api/v1/campus-ops/bookings/{id}/cancel" }],
  },
  {
    id: "inventory",
    label: "Lab Inventory",
    listEndpoint: "/api/v1/campus-ops/inventory",
    createEndpoint: "/api/v1/campus-ops/inventory",
    createLabel: "Add Inventory Item",
    createFields: [
      { name: "sku", label: "SKU", required: true },
      { name: "name", label: "Item Name", required: true },
      { name: "lab_name", label: "Lab / Location" },
      { name: "quantity_on_hand", label: "Qty", type: "number", defaultValue: 10 },
    ],
    columns: ["sku", "name", "lab_name", "quantity_on_hand", "reorder_level"],
  },
  {
    id: "visitors",
    label: "Gate Visitors",
    listEndpoint: "/api/v1/campus-ops/security/visitors",
    createEndpoint: "/api/v1/campus-ops/security/visitors/checkin",
    createLabel: "Check In Visitor",
    createFields: [
      { name: "visitor_name", label: "Visitor Name", required: true },
      { name: "purpose", label: "Purpose", required: true },
      { name: "phone", label: "Phone" },
      { name: "host_name", label: "Host Name" },
    ],
    columns: ["visitor_name", "purpose", "host_name", "checked_in_at", "checked_out_at"],
    rowActions: [{ label: "Check Out", method: "POST", endpoint: "/api/v1/campus-ops/security/visitors/{id}/checkout" }],
  },
  {
    id: "tickets",
    label: "Maintenance Tickets",
    listEndpoint: "/api/v1/campus-ops/maintenance/tickets",
    createEndpoint: "/api/v1/campus-ops/maintenance/tickets",
    createLabel: "Open Ticket",
    createFields: [
      { name: "title", label: "Title", required: true },
      { name: "description", label: "Description" },
      { name: "priority", label: "Priority", type: "select", options: ["LOW", "MEDIUM", "HIGH", "URGENT"], defaultValue: "MEDIUM" },
    ],
    columns: ["title", "priority", "status", "resolved_at"],
    rowActions: [
      { label: "Resolve", method: "POST", endpoint: "/api/v1/campus-ops/maintenance/tickets/{id}/resolve", tone: "primary" },
      {
        label: "Update",
        method: "PATCH",
        endpoint: "/api/v1/campus-ops/maintenance/tickets/{id}",
        fields: [{ name: "priority", label: "Priority", type: "select", options: ["LOW", "MEDIUM", "HIGH", "URGENT"] }],
      },
    ],
  },
  {
    id: "hostel-rooms",
    label: "Hostel Rooms",
    listEndpoint: "/api/v1/campus-ops/hostel/rooms",
    createEndpoint: "/api/v1/campus-ops/hostel/rooms",
    createLabel: "Add Hostel Room",
    createFields: [
      { name: "hostel_name", label: "Hostel Name", required: true },
      { name: "room_number", label: "Room Number", required: true },
      { name: "capacity", label: "Capacity", type: "number", defaultValue: 2 },
    ],
    columns: ["hostel_name", "room_number", "capacity", "occupied_count"],
  },
  {
    id: "hostel-allocations",
    label: "Hostel Allocations",
    listEndpoint: "/api/v1/campus-ops/hostel/allocations",
    createEndpoint: "/api/v1/campus-ops/hostel/allocations",
    createLabel: "Allocate Room",
    createFields: [
      { name: "room_id", label: "Room UUID", required: true },
      { name: "student_user_id", label: "Student User UUID", required: true },
    ],
    columns: ["student_user_id", "status", "allocated_at", "vacated_at"],
    rowActions: [{ label: "Vacate", method: "POST", endpoint: "/api/v1/campus-ops/hostel/allocations/{id}/vacate" }],
  },
  {
    id: "transport-routes",
    label: "Transport Routes",
    listEndpoint: "/api/v1/campus-ops/transport/routes",
    createEndpoint: "/api/v1/campus-ops/transport/routes",
    createLabel: "Add Transport Route",
    createFields: [
      { name: "route_code", label: "Route Code", required: true },
      { name: "name", label: "Route Name", required: true },
      { name: "vehicle_number", label: "Vehicle No." },
      { name: "capacity", label: "Capacity", type: "number", defaultValue: 45 },
    ],
    columns: ["route_code", "name", "vehicle_number", "capacity", "occupied_seats"],
  },
  {
    id: "transport-passes",
    label: "Transport Passes",
    listEndpoint: "/api/v1/campus-ops/transport/passes",
    createEndpoint: "/api/v1/campus-ops/transport/passes",
    createLabel: "Issue Pass",
    createFields: [
      { name: "route_id", label: "Route UUID", required: true },
      { name: "student_user_id", label: "Student User UUID", required: true },
      { name: "valid_until", label: "Valid Until", type: "date", required: true },
    ],
    columns: ["student_user_id", "valid_until", "status"],
    rowActions: [{ label: "Cancel Pass", method: "POST", endpoint: "/api/v1/campus-ops/transport/passes/{id}/cancel" }],
  },
  {
    id: "lib-books-v1",
    label: "Library Catalogue (v1)",
    listEndpoint: "/api/v1/campus-ops/library/books",
    createEndpoint: "/api/v1/campus-ops/library/books",
    createLabel: "Add Book",
    createFields: [
      { name: "isbn", label: "ISBN", required: true },
      { name: "title", label: "Title", required: true },
      { name: "author", label: "Author" },
      { name: "total_copies", label: "Total Copies", type: "number", defaultValue: 5 },
    ],
    columns: ["isbn", "title", "author", "available_copies", "total_copies"],
  },
  {
    id: "lib-loans-v1",
    label: "Library Loans (v1)",
    listEndpoint: "/api/v1/campus-ops/library/loans",
    createEndpoint: "/api/v1/campus-ops/library/loans",
    createLabel: "Issue Loan",
    createFields: [
      { name: "book_id", label: "Book UUID", required: true },
      { name: "borrower_user_id", label: "Borrower User UUID", required: true },
      { name: "due_date", label: "Due Date", type: "date", required: true },
    ],
    columns: ["borrower_user_id", "issued_at", "due_date", "fine_amount", "status"],
    rowActions: [{ label: "Return Book", method: "POST", endpoint: "/api/v1/campus-ops/library/loans/{id}/return", tone: "primary" }],
  },
  {
    id: "assets-registry",
    label: "Campus Assets",
    listEndpoint: "/api/v1/campus-ops/assets",
    createEndpoint: "/api/v1/campus-ops/assets",
    createLabel: "Register Asset",
    createFields: [
      { name: "asset_tag", label: "Asset Tag", required: true },
      { name: "name", label: "Asset Name", required: true },
      { name: "category", label: "Category", defaultValue: "EQUIPMENT" },
      { name: "purchase_cost", label: "Cost", defaultValue: "0.00" },
      { name: "purchase_date", label: "Purchase Date", type: "date" },
    ],
    columns: ["asset_tag", "name", "category", "purchase_cost", "status"],
  },
  {
    id: "laboratories",
    label: "Laboratories",
    listEndpoint: "/api/v1/campus-ops/laboratories",
    createEndpoint: "/api/v1/campus-ops/laboratories",
    createLabel: "Add Laboratory",
    createFields: [
      { name: "code", label: "Lab Code", required: true },
      { name: "name", label: "Lab Name", required: true },
      { name: "capacity", label: "Capacity", type: "number", defaultValue: 30 },
    ],
    columns: ["code", "name", "capacity", "is_active"],
  },
  {
    id: "purchase-orders",
    label: "Purchase Orders",
    listEndpoint: "/api/v1/campus-ops/purchase-orders",
    createEndpoint: "/api/v1/campus-ops/purchase-orders",
    createLabel: "Create PO",
    createFields: [
      { name: "po_number", label: "PO Number", required: true },
      { name: "vendor_id", label: "Vendor UUID", required: true },
      { name: "total_amount", label: "Total Amount", required: true, defaultValue: "0.00" },
    ],
    columns: ["po_number", "vendor_id", "total_amount", "status"],
  },
];

const FINANCE_LEDGER_TABS: V1TabSpec[] = [
  {
    id: "fee-heads",
    label: "Fee Heads",
    listEndpoint: "/api/v1/finance/fee-heads",
    createEndpoint: "/api/v1/finance/fee-heads",
    createLabel: "Add Fee Head",
    createFields: [
      { name: "code", label: "Code", required: true },
      { name: "name", label: "Name", required: true },
      { name: "category", label: "Category", defaultValue: "TUITION" },
    ],
    columns: ["code", "name", "category", "is_refundable", "is_active"],
    rowActions: [
      {
        label: "Update Head",
        method: "PATCH",
        endpoint: "/api/v1/finance/fee-heads/{id}",
        fields: [{ name: "name", label: "Name" }],
      },
    ],
  },
  {
    id: "fee-structures",
    label: "Fee Structures",
    listEndpoint: "/api/v1/finance/fee-structures",
    createEndpoint: "/api/v1/finance/fee-structures",
    createLabel: "Create Structure",
    createFields: [
      { name: "code", label: "Code", required: true },
      { name: "name", label: "Name", required: true },
      { name: "line_items", label: "Line Items JSON", type: "json", required: true, defaultValue: "[{\"head\":\"TUI-01\",\"amount\":50000}]" },
    ],
    columns: ["code", "name", "semester_number", "total_amount", "is_active"],
  },
  {
    id: "invoices",
    label: "Fee Invoices",
    listEndpoint: "/api/v1/finance/invoices",
    createEndpoint: "/api/v1/finance/invoices",
    createLabel: "Issue Invoice",
    createFields: [
      { name: "account_ref", label: "Account Ref (email)", required: true },
      { name: "total_amount", label: "Total Amount", type: "number" },
      { name: "due_date", label: "Due Date", type: "date" },
    ],
    columns: ["invoice_number", "total_amount", "paid_amount", "refunded_amount", "due_date", "status"],
    rowActions: [
      { label: "Add Late Fee", method: "POST", endpoint: "/api/v1/finance/invoices/{id}/late-fee", fields: [{ name: "amount", label: "Late Fee", type: "number", required: true }] },
      { label: "Waive", method: "POST", endpoint: "/api/v1/finance/invoices/{id}/waive", fields: [{ name: "amount", label: "Waive Amount", type: "number", required: true }, { name: "reason", label: "Reason" }] },
      { label: "Cancel", method: "POST", endpoint: "/api/v1/finance/invoices/{id}/cancel" },
    ],
  },
  {
    id: "payments",
    label: "Payments",
    listEndpoint: "/api/v1/finance/payments",
    createEndpoint: "/api/v1/finance/payments/record",
    createLabel: "Record Payment",
    createFields: [
      { name: "invoice_id", label: "Invoice UUID", required: true },
      { name: "amount", label: "Amount", type: "number", required: true },
      { name: "gateway", label: "Gateway", defaultValue: "OFFLINE" },
    ],
    columns: ["gateway", "amount", "currency", "status", "webhook_verified", "paid_at"],
  },
  {
    id: "receipts",
    label: "Receipts",
    listEndpoint: "/api/v1/finance/receipts",
    columns: ["receipt_number", "amount", "issued_at", "invoice_id"],
  },
  {
    id: "dues",
    label: "Outstanding Dues",
    listEndpoint: "/api/v1/finance/dues",
    columns: ["account_ref", "total_billed", "total_paid", "balance_due"],
  },
  {
    id: "refunds",
    label: "Refund Requests",
    listEndpoint: "/api/v1/finance/refunds",
    createEndpoint: "/api/v1/finance/refunds",
    createLabel: "Request Refund",
    createFields: [
      { name: "payment_id", label: "Payment UUID", required: true },
      { name: "amount", label: "Amount", type: "number", required: true },
      { name: "reason", label: "Reason" },
    ],
    columns: ["amount", "reason", "status", "processed_at"],
    rowActions: [
      { label: "Process", method: "POST", endpoint: "/api/v1/finance/refunds/{id}/process", tone: "primary" },
      { label: "Reject", method: "POST", endpoint: "/api/v1/finance/refunds/{id}/reject", fields: [{ name: "reason", label: "Reason" }] },
    ],
  },
  {
    id: "budgets",
    label: "Department Budgets",
    listEndpoint: "/api/v1/finance/budgets",
    createEndpoint: "/api/v1/finance/budgets",
    createLabel: "Allocate Budget",
    createFields: [
      { name: "fiscal_year", label: "Fiscal Year", required: true, defaultValue: "2026-27" },
      { name: "allocated_amount", label: "Allocated Amount", type: "number", required: true },
      { name: "department_id", label: "Department UUID" },
    ],
    columns: ["fiscal_year", "allocated_amount", "utilized_amount", "department_id"],
    rowActions: [
      { label: "Utilize", method: "POST", endpoint: "/api/v1/finance/budgets/{id}/utilize", fields: [{ name: "amount", label: "Amount", type: "number", required: true }, { name: "description", label: "Description" }] },
    ],
  },
  {
    id: "ledger",
    label: "Ledger Accounts",
    listEndpoint: "/api/v1/finance/ledger-accounts",
    columns: ["code", "name", "account_type", "balance"],
  },
  {
    id: "journals",
    label: "Journal Entries",
    listEndpoint: "/api/v1/finance/journals",
    columns: ["entry_number", "entry_date", "description", "total_debit", "total_credit"],
  },
  {
    id: "reconciliations",
    label: "Reconciliations",
    listEndpoint: "/api/v1/finance/reconciliations",
    createEndpoint: "/api/v1/finance/reconciliations",
    createLabel: "Run Reconciliation",
    createFields: [
      { name: "reconciliation_date", label: "Date", type: "date", required: true },
      { name: "statement_reference", label: "Bank Ref", required: true },
      { name: "expected_settlement_amount", label: "Expected Amount", type: "number", required: true },
    ],
    columns: ["reconciliation_date", "statement_reference", "expected_settlement_amount", "status"],
  },
  {
    id: "vendors",
    label: "Vendors",
    listEndpoint: "/api/v1/finance/vendors",
    createEndpoint: "/api/v1/finance/vendors",
    createLabel: "Add Vendor",
    createFields: [
      { name: "code", label: "Vendor Code", required: true },
      { name: "name", label: "Vendor Name", required: true },
      { name: "tax_id", label: "Tax ID / GSTIN" },
      { name: "contact_email", label: "Email" },
    ],
    columns: ["code", "name", "tax_id", "contact_email", "is_active"],
  },
  {
    id: "vendor-bills",
    label: "Vendor Bills",
    listEndpoint: "/api/v1/finance/vendor-bills",
    createEndpoint: "/api/v1/finance/vendor-bills",
    createLabel: "Record Vendor Bill",
    createFields: [
      { name: "vendor_id", label: "Vendor UUID", required: true },
      { name: "bill_number", label: "Bill Number", required: true },
      { name: "bill_date", label: "Bill Date", type: "date", required: true },
      { name: "due_date", label: "Due Date", type: "date", required: true },
      { name: "amount", label: "Amount", required: true, defaultValue: "0.00" },
      { name: "description", label: "Description" },
    ],
    columns: ["bill_number", "vendor_id", "bill_date", "due_date", "amount", "status"],
    rowActions: [{ label: "Pay Bill", method: "POST", endpoint: "/api/v1/finance/vendor-bills/{id}/pay", tone: "primary" }],
  },
];

const SECURITY_DPDP_TABS: V1TabSpec[] = [
  {
    id: "consents",
    label: "DPDP Consents",
    listEndpoint: "/api/v1/system/dpdp/consents",
    createEndpoint: "/api/v1/system/dpdp/consents",
    createLabel: "Record Consent",
    createFields: [
      { name: "subject_email", label: "Email", required: true },
      { name: "purpose", label: "Purpose", required: true },
    ],
    columns: ["subject_email", "purpose", "granted", "version", "granted_at", "withdrawn_at"],
    rowActions: [{ label: "Withdraw", method: "POST", endpoint: "/api/v1/system/dpdp/consents/{id}/withdraw" }],
  },
  {
    id: "dpdp-requests",
    label: "DPDP Data Requests",
    listEndpoint: "/api/v1/system/dpdp/requests",
    createEndpoint: "/api/v1/system/dpdp/requests",
    createLabel: "Request Data Export / Erasure",
    createFields: [
      { name: "request_type", label: "Request Type", type: "select", options: ["EXPORT", "ERASURE", "CORRECTION"], required: true },
      { name: "subject_email", label: "Email", required: true },
      { name: "reason", label: "Reason" },
    ],
    columns: ["request_type", "subject_email", "status", "created_at"],
    rowActions: [
      {
        label: "Process Request",
        method: "POST",
        endpoint: "/api/v1/system/dpdp/requests/{id}/process",
        tone: "primary",
        fields: [
          { name: "status", label: "Decision", type: "select", options: ["COMPLETED", "REJECTED"], required: true },
          { name: "resolution_notes", label: "Notes" },
        ],
      },
    ],
  },
];

const SYSTEM_GOV_TABS: V1TabSpec[] = [
  {
    id: "institutions",
    label: "Institutions",
    listEndpoint: "/api/v1/system/institutions",
    columns: ["code", "name", "slug", "status", "dpdp_dpo_email"],
    rowActions: [
      {
        label: "Update",
        method: "PATCH",
        endpoint: "/api/v1/system/institutions/{id}",
        fields: [{ name: "name", label: "Name" }, { name: "dpdp_dpo_email", label: "DPO Email" }],
      },
    ],
  },
  {
    id: "campuses",
    label: "Campuses",
    listEndpoint: "/api/v1/system/campuses",
    createEndpoint: "/api/v1/system/campuses",
    createLabel: "Add Campus",
    createFields: [
      { name: "code", label: "Campus Code", required: true },
      { name: "name", label: "Campus Name", required: true },
      { name: "city", label: "City" },
      { name: "state", label: "State" },
    ],
    columns: ["code", "name", "city", "state", "is_main", "is_active"],
    rowActions: [
      {
        label: "Update Campus",
        method: "PATCH",
        endpoint: "/api/v1/system/campuses/{id}",
        fields: [{ name: "name", label: "Name" }, { name: "city", label: "City" }],
      },
    ],
  },
  {
    id: "departments",
    label: "Departments",
    listEndpoint: "/api/v1/system/departments",
    createEndpoint: "/api/v1/system/departments",
    createLabel: "Add Department",
    createFields: [
      { name: "code", label: "Dept Code", required: true },
      { name: "name", label: "Dept Name", required: true },
      { name: "department_type", label: "Type", type: "select", options: ["ACADEMIC", "ADMIN"], defaultValue: "ACADEMIC" },
    ],
    columns: ["code", "name", "department_type", "is_active"],
    rowActions: [
      {
        label: "Update Dept",
        method: "PATCH",
        endpoint: "/api/v1/system/departments/{id}",
        fields: [{ name: "name", label: "Name" }],
      },
    ],
  },
  {
    id: "schools",
    label: "Schools / Faculties",
    listEndpoint: "/api/v1/system/schools",
    createEndpoint: "/api/v1/system/schools",
    createLabel: "Add School",
    createFields: [
      { name: "code", label: "School Code", required: true },
      { name: "name", label: "School Name", required: true },
      { name: "campus_id", label: "Campus UUID" },
      { name: "dean_user_id", label: "Dean User UUID" },
    ],
    columns: ["code", "name", "campus_id", "is_active"],
  },
  {
    id: "sys-users",
    label: "Users (v1)",
    listEndpoint: "/api/v1/system/users",
    createEndpoint: "/api/v1/system/users",
    createLabel: "Create User",
    createFields: [
      { name: "email", label: "Email", required: true },
      { name: "full_name", label: "Full Name", required: true },
      { name: "password", label: "Password", required: true },
      { name: "phone", label: "Phone" },
    ],
    columns: ["email", "full_name", "is_active", "mfa_enabled"],
    rowActions: [
      {
        label: "Update User",
        method: "PATCH",
        endpoint: "/api/v1/system/users/{id}",
        fields: [{ name: "full_name", label: "Full Name" }, { name: "phone", label: "Phone" }],
      },
      {
        label: "Assign Role",
        method: "POST",
        endpoint: "/api/v1/system/users/{id}/roles",
        fields: [{ name: "role_id", label: "Role UUID", required: true }],
      },
    ],
  },
  {
    id: "roles",
    label: "Roles & Permissions",
    listEndpoint: "/api/v1/system/roles",
    createEndpoint: "/api/v1/system/roles",
    createLabel: "Create Role",
    createFields: [
      { name: "code", label: "Role Code", required: true },
      { name: "name", label: "Role Name", required: true },
      { name: "description", label: "Description" },
    ],
    columns: ["code", "name", "is_system_role", "is_active"],
    rowActions: [
      {
        label: "Set Permissions",
        method: "PUT",
        endpoint: "/api/v1/system/roles/{id}/permissions",
        fields: [{ name: "permission_codes", label: "Permission Codes JSON", type: "json", required: true }],
      },
    ],
  },
  {
    id: "permissions",
    label: "Permission Catalog",
    listEndpoint: "/api/v1/system/permissions",
    columns: ["code", "module", "description"],
  },
  {
    id: "workflows",
    label: "Approval Workflows",
    listEndpoint: "/api/v1/system/approvals/workflows",
    columns: ["code", "name", "entity_type", "is_active"],
  },
  {
    id: "approval-requests",
    label: "Approval Requests (v1)",
    listEndpoint: "/api/v1/system/approvals/requests",
    createEndpoint: "/api/v1/system/approvals/requests",
    createLabel: "Submit Approval",
    createFields: [
      { name: "workflow_code", label: "Workflow Code", required: true, defaultValue: "WF-LEAVE-STD" },
      { name: "entity_type", label: "Entity Type", required: true, defaultValue: "LEAVE" },
      { name: "entity_id", label: "Entity UUID", required: true },
      { name: "title", label: "Title", required: true },
    ],
    columns: ["title", "entity_type", "status", "current_step"],
    rowActions: [
      {
        label: "Decide",
        method: "POST",
        endpoint: "/api/v1/system/approvals/requests/{id}/decide",
        tone: "primary",
        fields: [{ name: "decision", label: "Decision", type: "select", options: ["APPROVED", "REJECTED"], required: true }, { name: "comment", label: "Comment" }],
      },
    ],
  },
  {
    id: "documents",
    label: "Document Vault",
    listEndpoint: "/api/v1/system/documents",
    columns: ["title", "category", "original_filename", "scan_status"],
    rowActions: [{ label: "Delete", method: "DELETE", endpoint: "/api/v1/system/documents/{id}", tone: "danger" }],
  },
  {
    id: "circulars-v1",
    label: "Circulars",
    listEndpoint: "/api/v1/communication/circulars",
    createEndpoint: "/api/v1/communication/circulars",
    createLabel: "Draft Circular",
    createFields: [
      { name: "title", label: "Title", required: true },
      { name: "body", label: "Body", required: true },
      { name: "category", label: "Category", type: "select", options: ["GENERAL", "ACADEMIC", "EXAM", "FINANCE", "URGENT"], defaultValue: "GENERAL" },
    ],
    columns: ["title", "category", "target_audience", "status", "published_at"],
    rowActions: [
      { label: "Publish", method: "POST", endpoint: "/api/v1/communication/circulars/{id}/publish", tone: "primary" },
      { label: "Broadcast", method: "POST", endpoint: "/api/v1/communication/circulars/{id}/broadcast" },
      { label: "Archive", method: "POST", endpoint: "/api/v1/communication/circulars/{id}/archive" },
    ],
  },
  {
    id: "notif-logs",
    label: "Notification Dispatch",
    listEndpoint: "/api/v1/communication/notifications",
    createEndpoint: "/api/v1/communication/notifications/send",
    createLabel: "Send Notification",
    createFields: [
      { name: "channel", label: "Channel", type: "select", options: ["EMAIL", "SMS", "PUSH"], required: true },
      { name: "recipient_address", label: "Recipient Email/Phone", required: true },
      { name: "subject", label: "Subject" },
      { name: "body", label: "Body" },
    ],
    columns: ["channel", "recipient_address", "subject", "status", "attempts"],
    rowActions: [{ label: "Retry", method: "POST", endpoint: "/api/v1/communication/notifications/{id}/retry" }],
  },
  {
    id: "api-keys",
    label: "API Keys",
    listEndpoint: "/api/v1/system/api-keys",
    createEndpoint: "/api/v1/system/api-keys",
    createLabel: "Issue API Key",
    createFields: [
      { name: "name", label: "Key Name", required: true },
      { name: "scopes", label: "Scopes (comma-separated or JSON)", type: "json", required: true, defaultValue: "[\"read\"]" },
    ],
    columns: ["name", "prefix", "is_active", "last_used_at"],
    rowActions: [{ label: "Revoke Key", method: "POST", endpoint: "/api/v1/system/api-keys/{id}/revoke" }],
  },
  {
    id: "backups",
    label: "Backups",
    listEndpoint: "/api/v1/system/backups",
    createEndpoint: "/api/v1/system/backups",
    createLabel: "Trigger Backup",
    createFields: [{ name: "backup_type", label: "Type", type: "select", options: ["FULL", "INCREMENTAL"], defaultValue: "FULL" }],
    columns: ["backup_type", "status", "size_bytes", "completed_at"],
  },
  {
    id: "templates",
    label: "Notification Templates",
    listEndpoint: "/api/v1/communication/templates",
    createEndpoint: "/api/v1/communication/templates",
    createLabel: "Add Template",
    createFields: [
      { name: "code", label: "Code", required: true },
      { name: "name", label: "Name", required: true },
      { name: "channel", label: "Channel", type: "select", options: ["EMAIL", "SMS", "PUSH"], defaultValue: "EMAIL", required: true },
      { name: "subject_template", label: "Subject Template" },
      { name: "body_template", label: "Body Template", required: true },
    ],
    columns: ["code", "name", "channel", "is_active"],
  },
  {
    id: "audit",
    label: "System Audit Logs",
    listEndpoint: "/api/v1/system/audit-logs",
    columns: ["action", "resource_type", "actor_email", "ip_address", "created_at"],
  },
  ...SECURITY_DPDP_TABS,
];

export function resolveV1ModuleSpec(role: string, moduleName: string): V1ModuleSpec | null {
  const canManagePlacement = ["principal", "super_admin", "hod"].includes(role);
  const canManageGrad = ["academic_admin", "exam_controller", "principal", "super_admin"].includes(role);
  const canManageAlumni = ["principal", "super_admin", "hod"].includes(role);
  const canManageStudentDev = ["faculty", "hod", "principal", "accountant", "super_admin"].includes(role);
  const canManageHr = ["principal", "hod", "accountant", "super_admin"].includes(role);
  const canManageTeaching = ["faculty", "hod", "academic_admin", "super_admin"].includes(role);

  switch (moduleName) {
    case "Placements & Internships":
    case "Placement Governance":
    case "Alumni & Career Drives":
      return {
        title: moduleName,
        subtitle: "Campus recruitment drives, employer directory, applications, offers, and internships.",
        tabs: [
          tabPlacementDrives(canManagePlacement),
          tabPlacementApps(canManagePlacement),
          tabPlacementOffers(canManagePlacement),
          tabInternships,
          tabPlacementEmployers,
          tabTrainings(canManagePlacement),
          tabResumes,
        ],
      };

    case "Research & Publications":
    case "Research & Grants":
    case "Research & Innovation":
    case "Research and Publication Data":
      return {
        title: moduleName,
        subtitle: "Research grants, indexed publications, patent filings, and PhD scholar progression.",
        tabs: RESEARCH_TABS,
      };

    case "Graduation & Convocation":
      return {
        title: moduleName,
        subtitle: "No-dues clearances, convocation ceremonies, and degree certificate issuance & verification.",
        tabs: GRADUATION_TABS(canManageGrad),
      };

    case "Alumni Relations":
    case "Alumni & Donations":
    case "Graduation & Alumni":
      return {
        title: moduleName,
        subtitle:
          moduleName === "Graduation & Alumni"
            ? "Graduation clearances, convocations, degree certificates, alumni directory, events, and mentorship."
            : "Alumni network directory, homecoming events, student mentorships, and endowment donations.",
        tabs:
          moduleName === "Graduation & Alumni"
            ? [...GRADUATION_TABS(canManageGrad), ...ALUMNI_TABS(canManageAlumni)]
            : ALUMNI_TABS(canManageAlumni),
      };

    case "Admissions & Enrolment Pipeline":
      return {
        title: moduleName,
        subtitle: "End-to-end admission cycles, enquiries, applications, seat matrix, merit list, offers, and enrolment.",
        tabs: ADMISSIONS_TABS,
      };

    case "Student Welfare & Grievances":
    case "Student Welfare & Anti-Ragging":
    case "Counselling & Mentoring":
    case "Welfare & Grievances":
      return {
        title: moduleName,
        subtitle: "Scholarships/welfare aid, student grievances, counselling sessions, mentoring logs, and feedback surveys.",
        tabs: STUDENT_DEV_TABS(canManageStudentDev),
      };

    case "Study Materials & Quizzes":
    case "Study Materials":
    case "Lesson Plans":
    case "Course Progress":
      return {
        title: moduleName,
        subtitle: "Live course materials, diagnostic quizzes, student attempts, syllabus progress, and course feedback.",
        tabs: TEACHING_RESOURCES_TABS(canManageTeaching),
      };

    case "HR & Recruitment":
    case "Attendance and Leave":
      return {
        title: moduleName,
        subtitle: "Employee directory, faculty recruitment postings & hiring, daily attendance, leave balances, and exits.",
        tabs: HR_RECRUITMENT_TABS(canManageHr),
      };

    case "Campus Facilities & Bookings":
    case "Infrastructure Overview":
    case "Department Resources":
    case "Laboratories":
    case "Department Inventory":
      return {
        title: moduleName,
        subtitle: "Campus facilities, auditorium/lab bookings, lab inventory, gate visitor logs, and maintenance tickets.",
        tabs: CAMPUS_OPS_EXTRA_TABS,
      };

    case "Fee Structure Management":
    case "Journals & Reconciliation":
    case "Scholarships and Financial Adjustments":
      return {
        title: moduleName,
        subtitle: "Fee heads, structures, ledger accounts, double-entry journals, bank reconciliations, and welfare grants.",
        tabs: [...FINANCE_LEDGER_TABS, STUDENT_DEV_TABS(canManageStudentDev)[0]],
      };

    case "System Governance & Compliance":
    case "Integration Management":
    case "Global Notifications Configuration":
    case "Security Management":
    case "System Health and Monitoring":
      return {
        title: moduleName,
        subtitle: "Institution governance, campuses, RBAC roles, approval workflows, API keys, backups, templates, audit logs & DPDP.",
        includeSecurityPanel: true,
        tabs: SYSTEM_GOV_TABS,
      };

    case "Account Security & MFA":
    case "Settings":
      return {
        title: moduleName,
        subtitle: "Two-factor authentication (TOTP), active refresh sessions, and DPDP privacy consents/requests.",
        includeSecurityPanel: true,
        tabs: SECURITY_DPDP_TABS,
      };

    case "Academic Setup & Progression":
      return {
        title: moduleName,
        subtitle: "Academic years, semesters, programmes, regulations, courses, offerings, registrations & progressions.",
        tabs: [
          {
            id: "years",
            label: "Academic Years",
            listEndpoint: "/api/v1/academic/years",
            createEndpoint: "/api/v1/academic/years",
            createLabel: "Add Academic Year",
            createFields: [
              { name: "code", label: "Code", required: true },
              { name: "name", label: "Name", required: true },
              { name: "start_date", label: "Start Date", type: "date", required: true },
              { name: "end_date", label: "End Date", type: "date", required: true },
            ],
            columns: ["code", "name", "start_date", "end_date", "is_current"],
            rowActions: [
              { label: "Update", method: "PATCH", endpoint: "/api/v1/academic/years/{id}", fields: [{ name: "name", label: "Name" }] },
            ],
          },
          {
            id: "semesters",
            label: "Semesters",
            listEndpoint: "/api/v1/academic/semesters",
            columns: ["code", "name", "term_number", "registration_open", "is_current"],
            rowActions: [
              { label: "Update", method: "PATCH", endpoint: "/api/v1/academic/semesters/{id}", fields: [{ name: "registration_open", label: "Registration Open", type: "boolean" }] },
            ],
          },
          {
            id: "programmes",
            label: "Programmes",
            listEndpoint: "/api/v1/academic/programmes",
            columns: ["code", "name", "degree_level", "duration_years", "total_semesters"],
            rowActions: [
              { label: "Update", method: "PATCH", endpoint: "/api/v1/academic/programmes/{id}", fields: [{ name: "name", label: "Name" }] },
            ],
          },
          {
            id: "regulations",
            label: "Regulations",
            listEndpoint: "/api/v1/academic/regulations",
            createEndpoint: "/api/v1/academic/regulations",
            createLabel: "Add Regulation",
            createFields: [
              { name: "code", label: "Code", required: true },
              { name: "name", label: "Name", required: true },
              { name: "min_attendance_percent", label: "Min Attendance %", type: "number", defaultValue: 75 },
            ],
            columns: ["code", "name", "min_attendance_percent", "min_cgpa_for_promotion", "is_active"],
          },
          {
            id: "calendar",
            label: "Academic Calendar (v1)",
            listEndpoint: "/api/v1/academic/calendar",
            createEndpoint: "/api/v1/academic/calendar",
            createLabel: "Add Calendar Event",
            createFields: [
              { name: "academic_year_id", label: "Academic Year UUID", required: true },
              { name: "title", label: "Title", required: true },
              { name: "start_date", label: "Start Date", type: "date", required: true },
              { name: "end_date", label: "End Date", type: "date", required: true },
            ],
            columns: ["title", "event_type", "start_date", "end_date", "is_working_day"],
            rowActions: [{ label: "Delete", method: "DELETE", endpoint: "/api/v1/academic/calendar/{id}", tone: "danger" }],
          },
          {
            id: "courses",
            label: "Courses",
            listEndpoint: "/api/v1/academic/courses",
            columns: ["code", "title", "course_type", "credits", "max_marks"],
            rowActions: [
              { label: "Update", method: "PATCH", endpoint: "/api/v1/academic/courses/{id}", fields: [{ name: "title", label: "Title" }, { name: "credits", label: "Credits", type: "number" }] },
            ],
          },
          {
            id: "offerings",
            label: "Offerings",
            listEndpoint: "/api/v1/academic/offerings",
            columns: ["id", "section", "max_capacity", "is_active"],
          },
          {
            id: "registrations",
            label: "Registrations",
            listEndpoint: "/api/v1/academic/registrations",
            columns: ["student_user_id", "registration_type", "credits_snapshot", "status"],
            rowActions: [
              { label: "Complete", method: "POST", endpoint: "/api/v1/academic/registrations/{id}/complete" },
              { label: "Drop", method: "POST", endpoint: "/api/v1/academic/registrations/{id}/drop" },
            ],
          },
          {
            id: "reg-summary",
            label: "Registration Summary",
            listEndpoint: "/api/academic-admin/registrations-summary",
            columns: ["course_code", "course_title", "semester", "section", "enrolled_count", "max_capacity"],
          },
          {
            id: "workload",
            label: "Faculty Workload",
            listEndpoint: "/api/academic-admin/faculty-workload",
          },
          {
            id: "elective-groups",
            label: "Elective Groups",
            listEndpoint: "/api/v1/academic/elective-groups",
            createEndpoint: "/api/v1/academic/elective-groups",
            createLabel: "Create Elective Group",
            createFields: [
              { name: "programme_id", label: "Programme UUID", required: true },
              { name: "semester_number", label: "Semester", type: "number", required: true, defaultValue: 5 },
              { name: "name", label: "Group Name", required: true },
              { name: "min_courses", label: "Min Courses", type: "number", defaultValue: 1 },
              { name: "max_courses", label: "Max Courses", type: "number", defaultValue: 2 },
            ],
            columns: ["name", "semester_number", "min_courses", "max_courses", "programme_id"],
          },
          {
            id: "progressions",
            label: "Progressions",
            listEndpoint: "/api/v1/academic/progressions",
            createEndpoint: "/api/v1/academic/progressions/evaluate",
            createLabel: "Evaluate Progression",
            createFields: [
              { name: "programme_id", label: "Programme UUID", required: true },
              { name: "academic_year_id", label: "Academic Year UUID", required: true },
              { name: "from_semester", label: "From Semester", type: "number", required: true },
            ],
          },
        ],
      };

    case "Transcripts & Verification":
    case "Examination API Operations":
      return {
        title: moduleName,
        subtitle: "Exam sessions, schedules, eligibility, marks, moderation, revaluations, results & transcripts.",
        tabs: [
          {
            id: "sessions",
            label: "Exam Sessions",
            listEndpoint: "/api/v1/exam/sessions",
            createEndpoint: "/api/v1/exam/sessions",
            createLabel: "Create Exam Session",
            createFields: [
              { name: "semester_id", label: "Semester UUID", required: true },
              { name: "code", label: "Code", required: true },
              { name: "name", label: "Name", required: true },
              { name: "start_date", label: "Start Date", type: "date", required: true },
              { name: "end_date", label: "End Date", type: "date", required: true },
            ],
            columns: ["code", "name", "exam_type", "start_date", "end_date", "results_published"],
            rowActions: [
              { label: "Publish Results", method: "POST", endpoint: "/api/v1/exam/sessions/{id}/publish", tone: "primary" },
              {
                label: "Seating Plan",
                method: "POST",
                endpoint: "/api/v1/exam/sessions/{id}/seating-plan",
                fields: [{ name: "rooms", label: "Rooms JSON", type: "json", required: true, defaultValue: "[{\"room_code\":\"EX-201\",\"capacity\":30}]" }],
              },
            ],
          },
          {
            id: "schedules",
            label: "Schedules",
            listEndpoint: "/api/v1/exam/schedules",
            createEndpoint: "/api/v1/exam/schedules",
            createLabel: "Add Schedule",
            createFields: [
              { name: "exam_session_id", label: "Exam Session UUID", required: true },
              { name: "course_id", label: "Course UUID", required: true },
              { name: "exam_date", label: "Date", type: "date", required: true },
              { name: "start_time", label: "Start Time", required: true, defaultValue: "09:30:00" },
              { name: "end_time", label: "End Time", required: true, defaultValue: "12:30:00" },
            ],
            columns: ["course_id", "exam_date", "start_time", "end_time", "max_marks"],
            rowActions: [{ label: "Delete", method: "DELETE", endpoint: "/api/v1/exam/schedules/{id}", tone: "danger" }],
          },
          {
            id: "eligibility",
            label: "Exam Eligibility",
            listEndpoint: "/api/v1/exam/eligibility",
            createEndpoint: "/api/v1/exam/eligibility",
            createLabel: "Evaluate Eligibility",
            createFields: [
              { name: "exam_session_id", label: "Session UUID", required: true },
              { name: "student_user_id", label: "Student UUID", required: true },
              { name: "course_id", label: "Course UUID", required: true },
              { name: "attendance_percent", label: "Attendance %", type: "number", required: true },
            ],
            columns: ["student_user_id", "course_id", "attendance_percent", "fee_cleared", "is_eligible"],
          },
          {
            id: "hall-tickets",
            label: "Hall Tickets (v1)",
            listEndpoint: "/api/v1/exam/hall-tickets",
            createEndpoint: "/api/v1/exam/hall-tickets",
            createLabel: "Issue Hall Ticket",
            createFields: [
              { name: "exam_session_id", label: "Session UUID", required: true },
              { name: "student_user_id", label: "Student UUID", required: true },
              { name: "room_code", label: "Room Code" },
              { name: "seat_number", label: "Seat Number" },
            ],
            columns: ["ticket_number", "student_user_id", "room_code", "seat_number", "issued_at"],
          },
          {
            id: "marks",
            label: "Marks Entries",
            listEndpoint: "/api/v1/exam/marks",
            createEndpoint: "/api/v1/exam/marks",
            createLabel: "Enter Marks",
            createFields: [
              { name: "exam_session_id", label: "Session UUID", required: true },
              { name: "course_id", label: "Course UUID", required: true },
              { name: "student_user_id", label: "Student UUID", required: true },
              { name: "internal_marks", label: "Internal Marks", type: "number", required: true },
              { name: "external_marks", label: "External Marks", type: "number", required: true },
            ],
            columns: ["course_id", "internal_marks", "external_marks", "total_marks", "grade", "passed", "locked"],
          },
          {
            id: "results",
            label: "Semester Results (v1)",
            listEndpoint: "/api/v1/exam/results",
            columns: ["student_user_id", "sgpa", "cgpa", "total_credits", "earned_credits", "result_status"],
            rowActions: [
              {
                label: "Update Status",
                method: "POST",
                endpoint: "/api/v1/exam/results/{id}/status",
                fields: [{ name: "withhold", label: "Withhold Result", type: "boolean", required: true }],
              },
              {
                label: "Generate Transcript",
                method: "POST",
                endpoint: "/api/v1/exam/transcripts/{row.student_user_id}",
                tone: "primary",
              },
            ],
          },
          {
            id: "revaluations",
            label: "Revaluations",
            listEndpoint: "/api/v1/exam/revaluations",
            columns: ["reason", "status", "revised_external_marks", "evaluator_remarks"],
            rowActions: [
              {
                label: "Resolve",
                method: "POST",
                endpoint: "/api/v1/exam/revaluations/{id}/resolve",
                fields: [
                  { name: "status", label: "Status", type: "select", options: ["APPROVED", "REJECTED"], required: true },
                  { name: "revised_external_marks", label: "Revised External Marks", type: "number" },
                  { name: "evaluator_remarks", label: "Remarks" },
                ],
              },
            ],
          },
          {
            id: "transcripts",
            label: "Transcripts",
            listEndpoint: "/api/v1/exam/transcripts",
            columns: ["transcript_number", "verification_hash", "cgpa", "total_credits_earned", "issued_at"],
          },
          {
            id: "exam-registrations",
            label: "Exam Registrations",
            listEndpoint: "/api/v1/exam/registrations",
            createEndpoint: "/api/v1/exam/registrations",
            createLabel: "Register Candidate",
            createFields: [
              { name: "exam_session_id", label: "Exam Session UUID", required: true },
              { name: "student_user_id", label: "Student User UUID", required: true },
              { name: "course_id", label: "Course UUID", required: true },
              { name: "exam_type", label: "Exam Type", type: "select", options: ["REGULAR", "SUPPLEMENTARY"], defaultValue: "REGULAR" },
              { name: "fee_cleared", label: "Fee Cleared", type: "boolean", defaultValue: true },
            ],
            columns: ["exam_session_id", "student_user_id", "course_id", "exam_type", "status"],
          },
          {
            id: "invigilators",
            label: "Invigilators",
            listEndpoint: "/api/v1/exam/invigilators",
            createEndpoint: "/api/v1/exam/invigilators",
            createLabel: "Assign Invigilator",
            createFields: [
              { name: "exam_schedule_id", label: "Schedule UUID", required: true },
              { name: "faculty_user_id", label: "Faculty User UUID", required: true },
              { name: "room_code", label: "Room Code", required: true },
              { name: "duty_role", label: "Duty Role", defaultValue: "INVIGILATOR" },
            ],
            columns: ["exam_schedule_id", "faculty_user_id", "room_code", "duty_role"],
          },
          {
            id: "question-papers",
            label: "Question Papers",
            listEndpoint: "/api/v1/exam/question-papers",
            createEndpoint: "/api/v1/exam/question-papers",
            createLabel: "Upload Question Paper",
            createFields: [
              { name: "exam_schedule_id", label: "Schedule UUID", required: true },
              { name: "document_id", label: "Document UUID", required: true },
              { name: "set_code", label: "Set Code", defaultValue: "SET-A" },
            ],
            columns: ["exam_schedule_id", "set_code", "status", "document_id"],
          },
          {
            id: "evaluators",
            label: "Evaluators",
            listEndpoint: "/api/v1/exam/evaluators",
            createEndpoint: "/api/v1/exam/evaluators",
            createLabel: "Assign Evaluator",
            createFields: [
              { name: "exam_schedule_id", label: "Schedule UUID", required: true },
              { name: "faculty_user_id", label: "Faculty User UUID", required: true },
              { name: "max_scripts", label: "Max Scripts", type: "number", defaultValue: 60 },
            ],
            columns: ["exam_schedule_id", "faculty_user_id", "max_scripts", "assigned_scripts", "status"],
          },
          {
            id: "answer-bundles",
            label: "Answer Bundles",
            listEndpoint: "/api/v1/exam/answer-bundles",
            createEndpoint: "/api/v1/exam/answer-bundles",
            createLabel: "Create Bundle",
            createFields: [
              { name: "exam_schedule_id", label: "Schedule UUID", required: true },
              { name: "bundle_code", label: "Bundle Code", required: true },
              { name: "anonymous_code_prefix", label: "Code Prefix" },
              { name: "script_count", label: "Script Count", type: "number", defaultValue: 30 },
              { name: "evaluator_user_id", label: "Evaluator User UUID" },
            ],
            columns: ["bundle_code", "anonymous_code_prefix", "script_count", "status"],
          },
        ],
      };

    case "Accreditation Cycle Configuration":
    case "Criteria Management":
    case "Evidence Management":
      return {
        title: moduleName,
        subtitle: "Accreditation cycles, criterion metrics, verified documentary evidence & IQAC audit reports.",
        tabs: [
          {
            id: "cycles",
            label: "Cycles",
            listEndpoint: "/api/v1/accreditation/cycles",
            createEndpoint: "/api/v1/accreditation/cycles",
            createLabel: "Create Cycle",
            createFields: [
              { name: "framework", label: "Framework", type: "select", options: ["NAAC", "NBA", "IQAC", "AISHE"], required: true },
              { name: "code", label: "Code", required: true },
              { name: "title", label: "Title", required: true },
              { name: "academic_year_code", label: "Academic Year", defaultValue: "2026-27" },
            ],
            columns: ["framework", "code", "title", "academic_year_code", "status"],
            rowActions: [
              {
                label: "Update Status",
                method: "PATCH",
                endpoint: "/api/v1/accreditation/cycles/{id}",
                fields: [{ name: "status", label: "Status", type: "select", options: ["IN_PROGRESS", "SUBMITTED", "ACCREDITED"], required: true }],
              },
            ],
          },
          {
            id: "metrics",
            label: "Metrics",
            listEndpoint: "/api/v1/accreditation/metrics",
            createEndpoint: "/api/v1/accreditation/metrics",
            createLabel: "Add Metric",
            createFields: [
              { name: "cycle_id", label: "Cycle UUID", required: true },
              { name: "criterion_code", label: "Criterion Code", required: true },
              { name: "title", label: "Title", required: true },
              { name: "target_value", label: "Target Value", type: "number" },
              { name: "achieved_value", label: "Achieved Value", type: "number" },
            ],
            columns: ["criterion_code", "title", "target_value", "achieved_value"],
          },
          {
            id: "evidence",
            label: "Evidence",
            listEndpoint: "/api/v1/accreditation/evidence",
            createEndpoint: "/api/v1/accreditation/evidence",
            createLabel: "Link Evidence",
            createFields: [
              { name: "metric_id", label: "Metric UUID", required: true },
              { name: "document_id", label: "Document UUID", required: true },
              { name: "title", label: "Title", required: true },
            ],
            columns: ["title", "document_id", "verified"],
          },
          {
            id: "iqac",
            label: "IQAC Reports",
            listEndpoint: "/api/v1/accreditation/iqac-reports",
            createEndpoint: "/api/v1/accreditation/iqac-reports",
            createLabel: "Generate IQAC Report",
            createFields: [
              { name: "cycle_id", label: "Cycle UUID", required: true },
              { name: "summary", label: "Summary" },
            ],
            columns: ["report_number", "overall_score", "summary", "generated_at"],
          },
          {
            id: "atrs",
            label: "Action Taken Reports",
            listEndpoint: "/api/v1/accreditation/action-taken-reports",
            createEndpoint: "/api/v1/accreditation/action-taken-reports",
            createLabel: "Create ATR",
            createFields: [
              { name: "cycle_id", label: "Cycle UUID", required: true },
              { name: "source", label: "Source", defaultValue: "STUDENT_FEEDBACK" },
              { name: "finding_summary", label: "Finding Summary", required: true },
              { name: "action_taken", label: "Action Taken" },
              { name: "target_date", label: "Target Date", type: "date" },
            ],
            columns: ["source", "finding_summary", "action_taken", "status", "target_date"],
          },
        ],
      };

    case "Placement & Alumni Outcomes":
      return {
        title: moduleName,
        subtitle: "Graduate placement drives, offers & alumni engagement metrics for NAAC.",
        tabs: [tabPlacementDrives(false), tabPlacementOffers(false), ...ALUMNI_TABS(false)],
      };

    case "Student Surveys & Feedback":
      return {
        title: moduleName,
        subtitle: "Institutional feedback surveys and student development responses.",
        tabs: [STUDENT_DEV_TABS(false)[4]],
      };

    default:
      return null;
  }
}
