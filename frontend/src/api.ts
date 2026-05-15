export type Notebook = {
  id: string;
  name: string;
  created_at: string;
};

export type DocumentItem = {
  id: string;
  filename: string;
  mime_type: string;
  status: string;
  created_at: string;
  chunk_count?: number;
};

export type Source = {
  chunk_id: string;
  doc_id: string;
  doc_name: string;
  heading: string;
  text: string;
};

export type ChatResponse = {
  answer: string;
  sources: Source[];
};

export type Asset = {
  id: string;
  notebook_id: string;
  type: "mindmap" | "quiz";
  title: string;
  source_doc_ids: string[];
  source_chunk_ids: string[];
  content_json: MindmapContent | QuizContent;
  created_at: string;
};

export type MindmapNode = {
  id: string;
  label: string;
  source_chunk_ids: string[];
  children: MindmapNode[];
};

export type MindmapContent = {
  title: string;
  summary: string;
  nodes: MindmapNode[];
};

export type QuizQuestion = {
  id: string;
  question: string;
  options: string[];
  answer: string;
  explanation: string;
  source_chunk_ids: string[];
};

export type QuizContent = {
  title: string;
  questions: QuizQuestion[];
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: init?.body instanceof FormData ? init.headers : { "Content-Type": "application/json", ...init?.headers }
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(body || response.statusText);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listNotebooks: () => request<Notebook[]>("/api/notebooks"),
  createNotebook: (name: string) => request<Notebook>("/api/notebooks", { method: "POST", body: JSON.stringify({ name }) }),
  listDocuments: (notebookId: string) => request<DocumentItem[]>(`/api/notebooks/${notebookId}/documents`),
  uploadDocument: (notebookId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentItem & { chunk_count: number }>(`/api/notebooks/${notebookId}/documents`, {
      method: "POST",
      body: form
    });
  },
  chat: (notebookId: string, question: string) =>
    request<ChatResponse>(`/api/notebooks/${notebookId}/chat`, {
      method: "POST",
      body: JSON.stringify({ question })
    }),
  listAssets: (notebookId: string) => request<Asset[]>(`/api/notebooks/${notebookId}/assets`),
  generateAsset: (notebookId: string, type: "mindmap" | "quiz") =>
    request<Asset>(`/api/notebooks/${notebookId}/assets/${type}`, { method: "POST" })
};
