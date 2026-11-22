export type UploadProgress = { loaded: number; total: number | null };

type UploadState = { active: boolean; progress: UploadProgress | null };
let uploadState: UploadState = { active: false, progress: null };
const uploadListeners = new Set<() => void>();

export function subscribeToUpload(listener: () => void) {
  uploadListeners.add(listener);
  return () => { uploadListeners.delete(listener); };
}

export function getUploadState() {
  return uploadState;
}

function setUploadState(state: UploadState) {
  uploadState = state;
  uploadListeners.forEach((listener) => listener());
}

interface MergeFilesProps {
  scopusFile?: File;
  wosFile?: File;
  searchTerm?: string;
  limit?: number;
  fullReferences?: boolean;
  outputFormat: "scopus" | "wos" | "openalex";
  title: string;
  onProgress?: (loaded: number, total: number | null) => void;
}

export async function MergeFiles({
  scopusFile,
  wosFile,
  outputFormat,
  limit,
  fullReferences,
  searchTerm,
  title,
  onProgress,
}: MergeFilesProps) {
  if (uploadState.active) {
    throw new Error("Já existe um envio em andamento.");
  }
  setUploadState({ active: true, progress: { loaded: 0, total: null } });
  const formData = new FormData();
  if (scopusFile) formData.append("scopusFile", scopusFile);
  if (wosFile) formData.append("wosFile", wosFile);
  if (searchTerm) formData.append("searchTerm", searchTerm);
  if (limit) formData.append("limit", String(limit));
  if (fullReferences) formData.append("fullReferences", "true");
  formData.append("outputFormat", outputFormat);
  formData.append("title", title);

  const warnBeforeLeaving = (event: BeforeUnloadEvent) => {
    event.preventDefault();
    event.returnValue = "";
  };
  window.addEventListener("beforeunload", warnBeforeLeaving);

  return new Promise<number>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("POST", "/api/process");
    request.setRequestHeader("X-NBVIZ-Title", encodeURIComponent(Array.from(title).slice(0, 128).join("")));
    request.upload.onprogress = (event) => {
      const total = event.lengthComputable ? event.total : null;
      setUploadState({ active: true, progress: { loaded: event.loaded, total } });
      onProgress?.(event.loaded, total);
    };
    request.onload = () => {
      if (request.status === 202) {
        resolve(202);
        return;
      }
      let message = "Não foi possível processar a base. Tente novamente.";
      try {
        const body = JSON.parse(request.responseText);
        if (typeof body?.message === "string") message = body.message;
      } catch {
        // Some servers return an empty or non-JSON error response.
      }
      reject(new Error(message));
    };
    request.onerror = () => reject(new Error("Não foi possível enviar os arquivos."));
    request.onabort = () => reject(new Error("O envio dos arquivos foi interrompido."));
    request.send(formData);
  }).finally(() => {
    window.removeEventListener("beforeunload", warnBeforeLeaving);
    setUploadState({ active: false, progress: null });
  });
}
