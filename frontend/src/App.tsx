import { FormEvent, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Brain, FileText, HelpCircle, MessageSquare, Plus, Send, UploadCloud } from "lucide-react";
import { api, Asset, ChatResponse, MindmapNode, QuizContent } from "./api";

type ChatItem = {
  role: "user" | "assistant";
  content: string;
  sources?: ChatResponse["sources"];
};

export function App() {
  const queryClient = useQueryClient();
  const [activeNotebookId, setActiveNotebookId] = useState<string>("");
  const [notebookName, setNotebookName] = useState("我的资料库");
  const [question, setQuestion] = useState("");
  const [chatItems, setChatItems] = useState<ChatItem[]>([]);
  const [selectedAssetId, setSelectedAssetId] = useState<string>("");

  const notebooks = useQuery({ queryKey: ["notebooks"], queryFn: api.listNotebooks });
  const activeNotebook = useMemo(
    () => notebooks.data?.find((item) => item.id === activeNotebookId) ?? notebooks.data?.[0],
    [activeNotebookId, notebooks.data]
  );
  const notebookId = activeNotebook?.id ?? "";

  const documents = useQuery({
    queryKey: ["documents", notebookId],
    queryFn: () => api.listDocuments(notebookId),
    enabled: Boolean(notebookId)
  });

  const assets = useQuery({
    queryKey: ["assets", notebookId],
    queryFn: () => api.listAssets(notebookId),
    enabled: Boolean(notebookId)
  });

  const createNotebook = useMutation({
    mutationFn: api.createNotebook,
    onSuccess: (notebook) => {
      setActiveNotebookId(notebook.id);
      queryClient.invalidateQueries({ queryKey: ["notebooks"] });
    }
  });

  const uploadDocument = useMutation({
    mutationFn: (file: File) => api.uploadDocument(notebookId, file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["documents", notebookId] });
    }
  });

  const sendQuestion = useMutation({
    mutationFn: (value: string) => api.chat(notebookId, value),
    onSuccess: (response, value) => {
      setChatItems((items) => [
        ...items,
        { role: "user", content: value },
        { role: "assistant", content: response.answer, sources: response.sources }
      ]);
      setQuestion("");
    }
  });

  const generateAsset = useMutation({
    mutationFn: (type: "mindmap" | "quiz") => api.generateAsset(notebookId, type),
    onSuccess: (asset) => {
      setSelectedAssetId(asset.id);
      queryClient.invalidateQueries({ queryKey: ["assets", notebookId] });
    }
  });

  const selectedAsset = assets.data?.find((asset) => asset.id === selectedAssetId) ?? assets.data?.[0];

  function handleNotebookSubmit(event: FormEvent) {
    event.preventDefault();
    createNotebook.mutate(notebookName);
  }

  function handleChatSubmit(event: FormEvent) {
    event.preventDefault();
    if (question.trim() && notebookId) {
      sendQuestion.mutate(question.trim());
    }
  }

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <span className="brandMark">N</span>
          <div>
            <strong>Notebook Lab</strong>
            <small>local RAG workspace</small>
          </div>
        </div>

        <form className="newNotebook" onSubmit={handleNotebookSubmit}>
          <input value={notebookName} onChange={(event) => setNotebookName(event.target.value)} />
          <button type="submit" title="创建 Notebook">
            <Plus size={16} />
          </button>
        </form>

        <nav className="notebookList">
          {(notebooks.data ?? []).map((notebook) => (
            <button
              key={notebook.id}
              className={notebook.id === notebookId ? "active" : ""}
              onClick={() => setActiveNotebookId(notebook.id)}
            >
              <FileText size={15} />
              <span>{notebook.name}</span>
            </button>
          ))}
        </nav>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <h1>{activeNotebook?.name ?? "创建一个 Notebook"}</h1>
            <p>{documents.data?.length ?? 0} 份资料 · {assets.data?.length ?? 0} 个生成资产</p>
          </div>
          <label className={`uploadButton ${!notebookId ? "disabled" : ""}`}>
            <UploadCloud size={17} />
            <span>上传资料</span>
            <input
              type="file"
              disabled={!notebookId}
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (file) uploadDocument.mutate(file);
                event.currentTarget.value = "";
              }}
            />
          </label>
        </header>

        <div className="contentGrid">
          <section className="panel documentsPanel">
            <div className="panelTitle">
              <FileText size={16} />
              <span>资料</span>
            </div>
            <div className="documentList">
              {(documents.data ?? []).map((document) => (
                <div className="documentRow" key={document.id}>
                  <strong>{document.filename}</strong>
                  <span>{document.status}</span>
                </div>
              ))}
              {!documents.data?.length && <p className="empty">上传资料后开始检索。</p>}
            </div>
          </section>

          <section className="panel chatPanel">
            <div className="panelTitle">
              <MessageSquare size={16} />
              <span>问答</span>
            </div>
            <div className="chatLog">
              {chatItems.map((item, index) => (
                <article className={`message ${item.role}`} key={`${item.role}-${index}`}>
                  <p>{item.content}</p>
                  {item.sources?.length ? (
                    <div className="sources">
                      {item.sources.slice(0, 3).map((source) => (
                        <span key={source.chunk_id}>{source.doc_name} · {source.heading}</span>
                      ))}
                    </div>
                  ) : null}
                </article>
              ))}
              {!chatItems.length && <p className="empty">向资料提问，回答会附带来源片段。</p>}
            </div>
            <form className="chatInput" onSubmit={handleChatSubmit}>
              <input
                value={question}
                disabled={!notebookId}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="问一个和资料相关的问题"
              />
              <button type="submit" disabled={!question.trim() || !notebookId || sendQuestion.isPending}>
                <Send size={16} />
              </button>
            </form>
          </section>

          <section className="panel assetsPanel">
            <div className="assetActions">
              <button disabled={!notebookId || generateAsset.isPending} onClick={() => generateAsset.mutate("mindmap")}>
                <Brain size={16} />
                <span>思维导图</span>
              </button>
              <button disabled={!notebookId || generateAsset.isPending} onClick={() => generateAsset.mutate("quiz")}>
                <HelpCircle size={16} />
                <span>Quiz</span>
              </button>
            </div>

            <div className="assetTabs">
              {(assets.data ?? []).map((asset) => (
                <button
                  key={asset.id}
                  className={selectedAsset?.id === asset.id ? "active" : ""}
                  onClick={() => setSelectedAssetId(asset.id)}
                >
                  {asset.type === "mindmap" ? "导图" : "Quiz"} · {asset.title}
                </button>
              ))}
            </div>

            <AssetPreview asset={selectedAsset} />
          </section>
        </div>
      </section>
    </main>
  );
}

function AssetPreview({ asset }: { asset?: Asset }) {
  if (!asset) {
    return <p className="empty">生成的思维导图和 Quiz 会保存在这里。</p>;
  }

  if (asset.type === "quiz") {
    const quiz = asset.content_json as QuizContent;
    return (
      <div className="quizList">
        {quiz.questions.slice(0, 5).map((question) => (
          <article key={question.id} className="quizItem">
            <strong>{question.question}</strong>
            <div>{question.options.map((option) => <span key={option}>{option}</span>)}</div>
          </article>
        ))}
      </div>
    );
  }

  const content = asset.content_json as { summary: string; nodes: MindmapNode[] };
  return (
    <div className="mindmap">
      <p>{content.summary}</p>
      {content.nodes.map((node) => (
        <MindmapBranch key={node.id} node={node} />
      ))}
    </div>
  );
}

function MindmapBranch({ node }: { node: MindmapNode }) {
  return (
    <div className="branch">
      <strong>{node.label}</strong>
      {node.children.map((child) => (
        <MindmapBranch key={child.id} node={child} />
      ))}
    </div>
  );
}
