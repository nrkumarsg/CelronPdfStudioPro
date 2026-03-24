import { ChangeEvent, useEffect, useMemo, useRef, useState } from "react";
import {
  Annotation,
  ChatResponse,
  DocumentSummary,
  brand,
  buildApiUrl,
  navSections,
} from "@celron/shared";

type ViewName = "workspace" | "help" | "about";
type ActionName = "merge" | "split" | "extract" | "reorder" | "rotate" | "delete";

type ApiDocumentResponse = {
  id: string;
  file_name: string;
  status: "ready" | "processing" | "error";
  page_count: number;
  updated_at: string;
  storage_path: string;
};

type ApiChatResponse = {
  answer: string;
  citations: Array<{
    label: string;
    pageReference?: {
      page: number;
      snippet?: string;
      bounds?: [number, number, number, number];
    };
    page_reference?: {
      page: number;
      snippet?: string;
      bounds?: [number, number, number, number];
    };
  }>;
};

type ApiJobResponse = {
  id: string;
  type: string;
  status: "queued" | "running" | "completed" | "failed";
  message: string;
  created_at: string;
  document_id?: string | null;
};

type SyncConnection = {
  provider: "google-drive" | "dropbox";
  connected: boolean;
  message: string;
  auth_url?: string | null;
};

type DocumentOperationPayload = {
  operation: ActionName;
  page_numbers: number[];
  annotation_payload: Record<string, unknown>;
  security_payload: Record<string, unknown>;
};

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

const starterAnnotations: Annotation[] = [
  { id: "ann-1", page: 2, kind: "highlight", color: "#d76f30", content: "Use document actions to create new PDFs from selected pages." },
  { id: "ann-2", page: 4, kind: "note", color: "#1d5f57", content: "Assistant answers are now generated from extracted PDF text." },
  { id: "ann-3", page: 8, kind: "stamp", color: "#10212b", content: "Cloud sync buttons report provider credential status." },
];

const helpSections = [
  {
    title: "Opening files",
    body: "Use Open to upload a local PDF into the backend. The file list will refresh and the selected document opens in the built-in viewer.",
  },
  {
    title: "Viewer",
    body: "The main panel uses the browser PDF renderer so you can scroll, zoom, and inspect the actual document rather than placeholder pages.",
  },
  {
    title: "Document actions",
    body: "Merge, split, extract, reorder, rotate, and delete all create new PDF outputs through the backend so your original upload stays available.",
  },
  {
    title: "AI assistant",
    body: "Ask questions against the selected PDF. The backend extracts text, ranks relevant pages, and returns page-based citations for the strongest matches.",
  },
  {
    title: "Cloud sync",
    body: "Google Drive now uses a local OAuth callback and Manual Sync uploads the selected PDF into your Drive after you authorize access.",
  },
  {
    title: "Current limits",
    body: "Scanned PDFs without selectable text still need OCR tooling on the server. Dropbox remains a placeholder until its OAuth flow is added.",
  },
];

function normalizeChatResponse(payload: ApiChatResponse): ChatResponse {
  return {
    answer: payload.answer,
    citations: payload.citations.map((citation) => ({
      label: citation.label,
      pageReference: citation.pageReference ?? citation.page_reference ?? { page: 1 },
    })),
  };
}

function normalizeDocument(payload: ApiDocumentResponse): DocumentSummary {
  return {
    id: payload.id,
    fileName: payload.file_name,
    status: payload.status,
    pageCount: payload.page_count,
    updatedAt: payload.updated_at,
  };
}

function parsePageList(input: string): number[] {
  return input
    .split(",")
    .map((part) => Number(part.trim()))
    .filter((value) => Number.isInteger(value) && value > 0);
}

function parseRanges(input: string): number[][] {
  return input
    .split(",")
    .map((segment) => segment.trim())
    .filter(Boolean)
    .map((segment) => {
      const [start, end] = segment.split("-").map((value) => Number(value.trim()));
      return [start, end || start];
    })
    .filter(([start, end]) => Number.isInteger(start) && Number.isInteger(end) && start > 0 && end > 0);
}

function formatTimestamp(value: string): string {
  return new Date(value).toLocaleString();
}

function App() {
  const [view, setView] = useState<ViewName>("workspace");
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState("");
  const [assistantPrompt, setAssistantPrompt] = useState("Summarize the key obligations in this agreement.");
  const [assistantResponse, setAssistantResponse] = useState<ChatResponse | null>(null);
  const [apiStatus, setApiStatus] = useState("Checking backend...");
  const [uploadMessage, setUploadMessage] = useState("Start the API to enable real PDF uploads.");
  const [actionMessage, setActionMessage] = useState("No document action has been run yet.");
  const [syncMessage, setSyncMessage] = useState("Provider status has not been checked yet.");
  const [isUploading, setIsUploading] = useState(false);
  const [isWorking, setIsWorking] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const selectedDocument = useMemo(
    () => documents.find((document) => document.id === selectedDocumentId) ?? documents[0],
    [documents, selectedDocumentId],
  );

  const viewerUrl = selectedDocument
    ? buildApiUrl(apiBaseUrl, `/documents/${selectedDocument.id}/file`)
    : "";

  async function refreshDocuments(preferredDocumentId?: string) {
    const response = await fetch(buildApiUrl(apiBaseUrl, "/documents"));
    if (!response.ok) {
      throw new Error("Could not load documents");
    }

    const payload = (await response.json()) as ApiDocumentResponse[];
    const nextDocuments = payload.map(normalizeDocument);
    setDocuments(nextDocuments);

    const nextSelectedId =
      preferredDocumentId && nextDocuments.some((document) => document.id === preferredDocumentId)
        ? preferredDocumentId
        : nextDocuments[0]?.id ?? "";
    setSelectedDocumentId(nextSelectedId);
  }

  useEffect(() => {
    async function bootstrap() {
      try {
        const healthResponse = await fetch(buildApiUrl(apiBaseUrl, "/health"));
        if (!healthResponse.ok) {
          throw new Error("Health check failed");
        }

        const payload = (await healthResponse.json()) as { status: string };
        setApiStatus(`Backend ${payload.status}`);
        await refreshDocuments();
        setUploadMessage("Choose Open to upload your first PDF or add another one.");
      } catch {
        setApiStatus("Backend unavailable");
        setUploadMessage("Start the API on port 8000 to upload and process PDFs.");
      }
    }

    void bootstrap();
  }, []);

  function openFilePicker() {
    fileInputRef.current?.click();
  }

  async function handleFileSelection(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";

    if (!file) {
      return;
    }

    setIsUploading(true);
    setUploadMessage(`Uploading ${file.name}...`);

    try {
      const formData = new FormData();
      formData.append("file", file);
      const response = await fetch(buildApiUrl(apiBaseUrl, "/documents"), {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error("Upload failed");
      }

      const payload = normalizeDocument((await response.json()) as ApiDocumentResponse);
      await refreshDocuments(payload.id);
      setApiStatus("Backend ok");
      setUploadMessage(`${payload.fileName} uploaded successfully.`);
      setActionMessage(`Loaded ${payload.fileName} with ${payload.pageCount} pages.`);
    } catch {
      setUploadMessage("Upload failed. Make sure the API server is running.");
    } finally {
      setIsUploading(false);
    }
  }

  async function runAssistant() {
    if (!selectedDocument) {
      setAssistantResponse({ answer: "Upload and select a PDF first.", citations: [] });
      return;
    }

    setIsWorking(true);
    try {
      const response = await fetch(buildApiUrl(apiBaseUrl, "/ai/chat"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          document_id: selectedDocument.id,
          prompt: assistantPrompt,
        }),
      });

      if (!response.ok) {
        throw new Error("Assistant request failed");
      }

      const payload = (await response.json()) as ApiChatResponse;
      setAssistantResponse(normalizeChatResponse(payload));
    } catch {
      setAssistantResponse({
        answer: "The assistant request failed. Check whether the API is running and the selected PDF still exists.",
        citations: [],
      });
    } finally {
      setIsWorking(false);
    }
  }

  function buildOperationPayload(action: ActionName): DocumentOperationPayload | null {
    if (!selectedDocument) {
      window.alert("Upload and select a document first.");
      return null;
    }

    if (action === "merge") {
      const options = documents.filter((document) => document.id !== selectedDocument.id);
      if (options.length === 0) {
        window.alert("Upload a second PDF before using merge.");
        return null;
      }

      const mergeTarget = window.prompt(
        `Enter the document ID to merge into ${selectedDocument.fileName}:\n${options
          .map((document) => `${document.id} - ${document.fileName}`)
          .join("\n")}`,
        options[0]?.id ?? "",
      );

      if (!mergeTarget) {
        return null;
      }

      return {
        operation: action,
        page_numbers: [],
        annotation_payload: { merge_document_id: mergeTarget.trim() },
        security_payload: {},
      };
    }

    if (action === "split") {
      const rangeInput = window.prompt("Enter split ranges like 1-2,3-5,6-6", "1-1");
      if (!rangeInput) {
        return null;
      }

      const ranges = parseRanges(rangeInput);
      if (ranges.length === 0) {
        window.alert("No valid ranges were provided.");
        return null;
      }

      return {
        operation: action,
        page_numbers: [],
        annotation_payload: { ranges },
        security_payload: {},
      };
    }

    if (action === "rotate") {
      const pageInput = window.prompt("Enter pages to rotate, for example 1,2,3. Leave blank for all pages.", "");
      const degreeInput = window.prompt("Rotate by how many degrees? Use 90, 180, or 270.", "90");
      const degrees = Number(degreeInput ?? "90");
      const pageNumbers = pageInput ? parsePageList(pageInput) : [];

      return {
        operation: action,
        page_numbers: pageNumbers,
        annotation_payload: { degrees },
        security_payload: {},
      };
    }

    if (action === "reorder") {
      const input = window.prompt(
        `Enter the full new page order using every page once. This PDF has ${selectedDocument.pageCount} pages.`,
        Array.from({ length: selectedDocument.pageCount }, (_, index) => String(index + 1)).join(","),
      );
      if (!input) {
        return null;
      }

      const pageNumbers = parsePageList(input);
      return {
        operation: action,
        page_numbers: pageNumbers,
        annotation_payload: {},
        security_payload: {},
      };
    }

    const input = window.prompt(`Enter page numbers for ${action}, for example 1,2,3`, "1");
    if (!input) {
      return null;
    }

    const pageNumbers = parsePageList(input);
    if (pageNumbers.length === 0) {
      window.alert("No valid pages were provided.");
      return null;
    }

    return {
      operation: action,
      page_numbers: pageNumbers,
      annotation_payload: {},
      security_payload: {},
    };
  }

  async function runDocumentAction(action: ActionName) {
    if (!selectedDocument) {
      setActionMessage("Upload a PDF before running document actions.");
      return;
    }

    const payload = buildOperationPayload(action);
    if (!payload) {
      return;
    }

    setIsWorking(true);
    setActionMessage(`${action} is running...`);

    try {
      const response = await fetch(buildApiUrl(apiBaseUrl, `/documents/${selectedDocument.id}/operations`), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const job = (await response.json()) as ApiJobResponse;
      if (!response.ok || job.status === "failed") {
        throw new Error(job.message || "Operation failed");
      }

      await refreshDocuments(job.document_id ?? selectedDocument.id);
      setActionMessage(job.message);
    } catch (error) {
      const message = error instanceof Error ? error.message : "Operation failed";
      setActionMessage(message);
    } finally {
      setIsWorking(false);
    }
  }

  async function connectProvider(provider: "google" | "dropbox") {
    setIsWorking(true);
    try {
      const response = await fetch(buildApiUrl(apiBaseUrl, `/sync/providers/${provider}/connect`), {
        method: "POST",
      });
      if (!response.ok) {
        throw new Error("Provider check failed");
      }
      const payload = (await response.json()) as SyncConnection;
      setSyncMessage(payload.message);
      if (payload.auth_url) {
        window.open(payload.auth_url, "_blank", "noopener,noreferrer");
      }
    } catch {
      setSyncMessage("Could not check provider status. Verify that the API is running.");
    } finally {
      setIsWorking(false);
    }
  }

  async function runManualSync() {
    if (!selectedDocument) {
      setSyncMessage("Select a document first so the sync job can reference it.");
      return;
    }

    const providerInput = window.prompt("Enter the sync provider: google-drive or dropbox", "google-drive");
    if (!providerInput) {
      return;
    }

    setIsWorking(true);
    try {
      const response = await fetch(buildApiUrl(apiBaseUrl, "/sync/jobs"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          provider: providerInput.trim(),
          document_id: selectedDocument.id,
          auto_sync: false,
        }),
      });

      const payload = (await response.json()) as ApiJobResponse;
      if (!response.ok) {
        throw new Error(payload.message || "Sync request failed");
      }
      setSyncMessage(payload.message);
    } catch {
      setSyncMessage("Sync could not be queued. Use google-drive or dropbox and keep the API running.");
    } finally {
      setIsWorking(false);
    }
  }

  function openSelectedDocument() {
    if (!selectedDocument) {
      return;
    }
    window.open(buildApiUrl(apiBaseUrl, `/documents/${selectedDocument.id}/file`), "_blank", "noopener,noreferrer");
  }

  return (
    <div className="min-h-screen bg-transparent text-ink">
      <div className="mx-auto flex min-h-screen max-w-[1600px] flex-col px-4 py-4 sm:px-6">
        <header className="mb-4 rounded-[28px] border border-white/70 bg-white/70 p-5 shadow-soft backdrop-blur">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div>
              <p className="text-sm uppercase tracking-[0.35em] text-steel">Personal PDF editor suite</p>
              <h1 className="mt-2 text-3xl font-semibold tracking-tight">{brand.productName}</h1>
              <p className="mt-2 max-w-3xl text-sm text-steel">
                Professional PDF workspace for viewing, editing, annotation, cloud sync, OCR, conversion,
                and AI-assisted document review.
              </p>
            </div>
            <div className="grid gap-2 text-sm text-steel sm:grid-cols-2">
              <div>
                <div className="font-semibold text-ink">Developed by</div>
                <div>{brand.company}</div>
              </div>
              <div>
                <div className="font-semibold text-ink">Support</div>
                <div>{brand.mobile}</div>
                <div>{brand.email}</div>
              </div>
            </div>
          </div>
          <nav className="mt-5 flex flex-wrap gap-2">
            <button
              className={`rounded-full px-4 py-2 text-sm ${view === "workspace" ? "bg-ink text-white" : "bg-mist text-ink"}`}
              onClick={() => setView("workspace")}
            >
              Workspace
            </button>
            <button
              className={`rounded-full px-4 py-2 text-sm ${view === "help" ? "bg-ink text-white" : "bg-mist text-ink"}`}
              onClick={() => setView("help")}
            >
              Help / How to Use
            </button>
            <button
              className={`rounded-full px-4 py-2 text-sm ${view === "about" ? "bg-ink text-white" : "bg-mist text-ink"}`}
              onClick={() => setView("about")}
            >
              About
            </button>
            <div className="ml-auto rounded-full bg-panel px-4 py-2 text-sm text-steel">{apiStatus}</div>
          </nav>
        </header>

        {view === "workspace" ? (
          <main className="grid flex-1 gap-4 lg:grid-cols-[280px,minmax(0,1fr),360px]">
            <aside className="rounded-[28px] border border-white/70 bg-white/75 p-4 shadow-soft backdrop-blur">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-lg font-semibold">Files</h2>
                  <p className="text-sm text-steel">Upload, browse, and reopen active PDFs</p>
                </div>
                <button
                  className="rounded-full bg-accent px-3 py-2 text-sm text-white disabled:cursor-not-allowed disabled:opacity-70"
                  onClick={openFilePicker}
                  disabled={isUploading}
                >
                  {isUploading ? "Uploading..." : "Open"}
                </button>
              </div>

              <input
                ref={fileInputRef}
                type="file"
                accept="application/pdf,.pdf"
                className="hidden"
                onChange={handleFileSelection}
              />

              <p className="mb-4 text-sm text-steel">{uploadMessage}</p>

              <div className="space-y-3">
                {documents.length === 0 ? (
                  <div className="rounded-3xl border border-dashed border-slate-300 bg-panel p-4 text-sm text-steel">
                    No PDFs uploaded yet.
                  </div>
                ) : null}

                {documents.map((document) => (
                  <button
                    key={document.id}
                    onClick={() => setSelectedDocumentId(document.id)}
                    className={`w-full rounded-3xl border p-4 text-left transition ${
                      selectedDocument?.id === document.id
                        ? "border-accent bg-[#fff4ec]"
                        : "border-slate-200 bg-panel hover:border-steel/40"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-medium break-all">{document.fileName}</div>
                        <div className="mt-1 text-sm text-steel">{document.pageCount} pages</div>
                        <div className="mt-1 text-xs text-steel">{document.id}</div>
                      </div>
                      <span className="rounded-full bg-white px-3 py-1 text-xs uppercase tracking-wide text-steel">
                        {document.status}
                      </span>
                    </div>
                  </button>
                ))}
              </div>

              <div className="mt-6">
                <h3 className="text-sm font-semibold uppercase tracking-[0.3em] text-steel">Toolbar scope</h3>
                <div className="mt-3 flex flex-wrap gap-2">
                  {["File", "Edit", "Annotate", "Security", "Convert", "Sync", "Help"].map((item) => (
                    <span key={item} className="rounded-full bg-mist px-3 py-2 text-sm text-ink">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            </aside>

            <section className="rounded-[34px] border border-white/70 bg-white/80 p-5 shadow-soft backdrop-blur">
              <div className="flex flex-wrap items-center gap-3 border-b border-slate-200 pb-4">
                {navSections.map((section) => (
                  <span key={section} className="rounded-full bg-panel px-4 py-2 text-sm text-steel">
                    {section}
                  </span>
                ))}
              </div>

              <div className="mt-5 grid gap-5 xl:grid-cols-[1fr,220px]">
                <div className="overflow-hidden rounded-[28px] border border-slate-200 bg-[#f8faf9]">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
                    <div>
                      <h2 className="text-xl font-semibold">{selectedDocument?.fileName ?? "No document selected"}</h2>
                      <p className="text-sm text-steel">
                        {selectedDocument
                          ? `${selectedDocument.pageCount} pages • Updated ${formatTimestamp(selectedDocument.updatedAt)}`
                          : "Upload a PDF to open it in the viewer."}
                      </p>
                    </div>
                    <div className="flex gap-2 text-sm">
                      <button className="rounded-full bg-white px-3 py-2 text-steel shadow-sm" onClick={openSelectedDocument}>
                        Open file
                      </button>
                      <button className="rounded-full bg-white px-3 py-2 text-steel shadow-sm" onClick={runAssistant}>
                        Search with AI
                      </button>
                    </div>
                  </div>

                  <div className="h-[760px] bg-white p-4">
                    {selectedDocument ? (
                      <iframe
                        key={viewerUrl}
                        src={viewerUrl}
                        title={selectedDocument.fileName}
                        className="h-full w-full rounded-[18px] border border-slate-200"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center rounded-[18px] border border-dashed border-steel/25 bg-gradient-to-b from-white to-[#f2f6f5] text-center text-sm text-steel">
                        Upload a PDF to start viewing and processing documents.
                      </div>
                    )}
                  </div>
                </div>

                <div className="rounded-[28px] border border-slate-200 bg-panel p-4">
                  <h3 className="text-lg font-semibold">Page actions</h3>
                  <div className="mt-3 grid gap-2 text-sm">
                    {(["Merge", "Split", "Extract", "Reorder", "Rotate", "Delete"] as const).map((action) => (
                      <button
                        key={action}
                        className="rounded-2xl bg-white px-4 py-3 text-left shadow-sm disabled:cursor-not-allowed disabled:opacity-70"
                        onClick={() => void runDocumentAction(action.toLowerCase() as ActionName)}
                        disabled={!selectedDocument || isWorking}
                      >
                        {action}
                      </button>
                    ))}
                  </div>

                  <div className="mt-4 rounded-2xl bg-white p-3 text-sm text-steel shadow-sm">{actionMessage}</div>

                  <h3 className="mt-6 text-lg font-semibold">Notes</h3>
                  <div className="mt-3 space-y-2">
                    {starterAnnotations.map((annotation) => (
                      <div key={annotation.id} className="rounded-2xl bg-white p-3 shadow-sm">
                        <div className="flex items-center justify-between">
                          <span className="font-medium capitalize">{annotation.kind}</span>
                          <span className="text-xs text-steel">Page {annotation.page}</span>
                        </div>
                        <p className="mt-2 text-sm text-steel">{annotation.content}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </section>

            <aside className="rounded-[28px] border border-white/70 bg-white/75 p-4 shadow-soft backdrop-blur">
              <div className="rounded-[24px] bg-ink p-4 text-white">
                <p className="text-xs uppercase tracking-[0.35em] text-white/70">AI Chat with PDF</p>
                <h2 className="mt-2 text-xl font-semibold">Document assistant</h2>
                <p className="mt-2 text-sm text-white/80">
                  Ask questions against the selected document and get page-linked answers from extracted PDF text.
                </p>
              </div>

              <label className="mt-4 block text-sm font-medium text-ink">Prompt</label>
              <textarea
                value={assistantPrompt}
                onChange={(event) => setAssistantPrompt(event.target.value)}
                className="mt-2 min-h-32 w-full rounded-3xl border border-slate-200 bg-panel px-4 py-3 text-sm outline-none ring-0"
              />
              <button
                className="mt-3 w-full rounded-full bg-accent px-4 py-3 font-medium text-white disabled:cursor-not-allowed disabled:opacity-70"
                onClick={runAssistant}
                disabled={!selectedDocument || isWorking}
              >
                {isWorking ? "Working..." : "Ask assistant"}
              </button>

              <div className="mt-6">
                <h3 className="text-lg font-semibold">Cloud sync</h3>
                <div className="mt-3 grid gap-2">
                  <button className="rounded-2xl bg-panel px-4 py-3 text-left text-sm text-ink" onClick={() => void connectProvider("google")}>
                    Connect Google Drive
                  </button>
                  <button className="rounded-2xl bg-panel px-4 py-3 text-left text-sm text-ink" onClick={() => void connectProvider("dropbox")}>
                    Connect Dropbox
                  </button>
                  <button className="rounded-2xl bg-panel px-4 py-3 text-left text-sm text-ink" onClick={runManualSync}>
                    Manual Sync
                  </button>
                </div>
                <div className="mt-3 rounded-2xl bg-panel p-3 text-sm text-steel">{syncMessage}</div>
              </div>

              <div className="mt-6">
                <h3 className="text-lg font-semibold">Assistant response</h3>
                <div className="mt-3 rounded-[24px] bg-panel p-4 text-sm text-steel">
                  <p>{assistantResponse?.answer ?? "No response yet. Upload a PDF and ask a question to query extracted text."}</p>
                  <div className="mt-4 space-y-2">
                    {assistantResponse?.citations.map((citation) => (
                      <div key={`${citation.label}-${citation.pageReference.page}`} className="rounded-2xl bg-white px-3 py-2 shadow-sm">
                        <div className="font-medium text-ink">
                          {citation.label} - Page {citation.pageReference.page}
                        </div>
                        <div className="mt-1 text-xs text-steel">{citation.pageReference.snippet ?? "No snippet available."}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </aside>
          </main>
        ) : null}

        {view === "help" ? (
          <main className="rounded-[34px] border border-white/70 bg-white/80 p-6 shadow-soft backdrop-blur">
            <div className="max-w-4xl">
              <p className="text-sm uppercase tracking-[0.35em] text-steel">Built-in guidance</p>
              <h2 className="mt-2 text-3xl font-semibold">Help / How to Use</h2>
              <p className="mt-3 text-steel">
                This page now describes the working flow in the current product instead of the earlier scaffold-only promise.
              </p>
            </div>
            <div className="mt-6 grid gap-4 md:grid-cols-2">
              {helpSections.map((section) => (
                <article key={section.title} className="rounded-[28px] bg-panel p-5 shadow-sm">
                  <h3 className="text-lg font-semibold">{section.title}</h3>
                  <p className="mt-2 text-sm leading-6 text-steel">{section.body}</p>
                </article>
              ))}
            </div>
          </main>
        ) : null}

        {view === "about" ? (
          <main className="rounded-[34px] border border-white/70 bg-white/80 p-6 shadow-soft backdrop-blur">
            <div className="grid gap-6 lg:grid-cols-[1.2fr,0.8fr]">
              <section className="rounded-[32px] bg-[#fff3e8] p-6">
                <p className="text-sm uppercase tracking-[0.35em] text-accentDark">About the product</p>
                <h2 className="mt-2 text-3xl font-semibold">{brand.productName}</h2>
                <p className="mt-4 max-w-2xl text-steel">
                  CELRON PDF Studio Pro is now wired for real local uploads, PDF viewing, core document operations,
                  document-grounded assistant answers, and a working Google Drive OAuth plus upload flow for local development.
                </p>
              </section>
              <section className="rounded-[32px] bg-panel p-6">
                <h3 className="text-lg font-semibold">Contact information</h3>
                <dl className="mt-4 space-y-4 text-sm">
                  <div>
                    <dt className="font-semibold text-ink">Developed by</dt>
                    <dd className="text-steel">{brand.company}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-ink">Mobile</dt>
                    <dd className="text-steel">{brand.mobile}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-ink">Email</dt>
                    <dd className="text-steel">{brand.email}</dd>
                  </div>
                </dl>
              </section>
            </div>
          </main>
        ) : null}
      </div>
    </div>
  );
}

export default App;
