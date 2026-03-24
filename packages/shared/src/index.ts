export const brand = {
  productName: "CELRON PDF Studio Pro",
  company: "CEL-RON TRADEMARKS",
  mobile: "+65 9768 5891",
  email: "sales@celron.net",
} as const;

export type PageReference = {
  page: number;
  snippet?: string;
  bounds?: [number, number, number, number];
};

export type DocumentSummary = {
  id: string;
  fileName: string;
  status: "ready" | "processing" | "error";
  pageCount: number;
  updatedAt: string;
};

export type AnnotationKind =
  | "highlight"
  | "note"
  | "shape"
  | "freehand"
  | "stamp"
  | "signature";

export type Annotation = {
  id: string;
  page: number;
  kind: AnnotationKind;
  color: string;
  content: string;
};

export type JobStatus = "queued" | "running" | "completed" | "failed";

export type ProcessingJob = {
  id: string;
  type: "operation" | "ocr" | "conversion" | "sync" | "ai-index";
  status: JobStatus;
  message: string;
  createdAt: string;
};

export type SyncProvider = "google-drive" | "dropbox";

export type Citation = {
  label: string;
  pageReference: PageReference;
};

export type ChatResponse = {
  answer: string;
  citations: Citation[];
};

export const navSections = [
  "Workspace",
  "AI Assistant",
  "Cloud Sync",
  "Help",
  "About",
] as const;

export function buildApiUrl(baseUrl: string, path: string): string {
  const normalizedBase = baseUrl.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${normalizedBase}${normalizedPath}`;
}
