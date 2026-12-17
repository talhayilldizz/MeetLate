export interface Report {
  id: number;
  session_id: number;
  title: string;
  format: "md";
  status: "completed";
  created_at: string;
}

export interface ReportContent {
  report_id: number;
  session_id: number;
  title: string;
  content: string;
}

export interface ReportGenerateResponse {
  session_id: number;
  status: "scheduled";
  message: string;
}

export interface ReportDeleteResponse {
  report_id: number;
  session_id: number;
  status: "deleted";
  files_removed: boolean;
}