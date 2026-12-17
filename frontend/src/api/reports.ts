import { apiGet } from "./client";
import type {
  Report,
  ReportContent,
  ReportGenerateResponse,
  ReportDeleteResponse,
} from "../types/report";
export async function getReports(): Promise<Report[]> {

  return apiGet<Report[]>("/reports");

}
export async function getReportContent(
  reportId: number
): Promise<ReportContent> {

  return apiGet<ReportContent>(
    `/reports/${reportId}/content`
  );

}


export async function getPendingReports(): Promise<number[]> {
  return apiGet<number[]>("/reports/generation-status");
}


async function request<T>(
  path: string,
  method: "POST" | "DELETE"
): Promise<T> {

  const response = await fetch(`/api${path}`, {
    method,
  });

  if (!response.ok) {

    const body = await response.json().catch(() => null);

    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : `Request failed (${response.status})`
    );

  }

  return response.json() as Promise<T>;

}


export async function generateReport(
  sessionId: number
): Promise<ReportGenerateResponse> {

  return request<ReportGenerateResponse>(
    `/reports/session/${sessionId}/generate`,
    "POST"
  );

}


export async function deleteReport(
  reportId: number
): Promise<ReportDeleteResponse> {

  return request<ReportDeleteResponse>(
    `/reports/${reportId}`,
    "DELETE"
  );

}


export function getReportDownloadUrl(
  reportId: number
): string {

  return `/api/reports/${reportId}/download`;

}