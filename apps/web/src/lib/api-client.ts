import { z } from "zod";

const acceptedAnalysisSchema = z.object({
  analysis_id: z.string().uuid(),
  access_token: z.string().min(20),
  status: z.enum(["queued", "extracting", "analyzing", "completed", "failed"]),
});

const problemSchema = z.object({
  code: z.string(),
  detail: z.string(),
});

export interface AcceptedAnalysis {
  analysisId: string;
  accessToken: string;
  status: "queued" | "extracting" | "analyzing" | "completed" | "failed";
}

export class ApiProblem extends Error {
  constructor(
    public readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiProblem";
  }
}

function apiUrl(path: string): string {
  const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
  return `${base.replace(/\/$/, "")}${path}`;
}

export async function uploadContract(file: File): Promise<AcceptedAnalysis> {
  const form = new FormData();
  form.set("file", file);
  const response = await fetch(apiUrl("/api/v1/analyses"), {
    method: "POST",
    body: form,
  });
  const payload: unknown = await response.json();
  if (!response.ok) {
    const parsed = problemSchema.safeParse(payload);
    if (parsed.success) {
      throw new ApiProblem(parsed.data.code, parsed.data.detail);
    }
    throw new ApiProblem("request_failed", "Не удалось загрузить договор. Попробуйте ещё раз.");
  }
  const accepted = acceptedAnalysisSchema.parse(payload);
  return {
    analysisId: accepted.analysis_id,
    accessToken: accepted.access_token,
    status: accepted.status,
  };
}

export function storeAnalysisToken(analysisId: string, accessToken: string): void {
  localStorage.setItem(`qadam:analysis:${analysisId}:token`, accessToken);
}

export function readAnalysisToken(analysisId: string): string | null {
  return localStorage.getItem(`qadam:analysis:${analysisId}:token`);
}
