export type ModelCategory =
  | "stt"
  | "translation"
  | "tts"
  | "agent";

export type ModelProvider =
  | "ollama"
  | "faster-whisper"
  | "piper";

export type ModelInstallStatus =
  | "installed"
  | "missing"
  | "incomplete"
  | "unknown";

export type DownloadStatus =
  | "pending"
  | "downloading"
  | "cancelling"
  | "cancelled"
  | "completed"
  | "failed"
  | "interrupted";

export type ModelRuntimeStatus =
  | "idle"
  | "loading"
  | "ready"
  | "failed"
  | "unloading";


export interface ModelCatalogItem {
  id: string;
  name: string;
  category: ModelCategory;
  provider: ModelProvider;

  model_name: string;
  description: string;

  selectable: boolean;
  required: boolean;

  language: string | null;
}


export interface ModelInventoryItem
  extends ModelCatalogItem {

  status: ModelInstallStatus;
  size_bytes: number | null;
  selected: boolean;
}


export interface GPUInfo {
  name: string;

  vram_total_mib: number;
  vram_free_mib: number;

  driver_version: string;
}


export interface HardwareInfo {
  scope: string;

  os: string;
  architecture: string;

  cpu_logical_cores: number | null;
  cpu_physical_cores: number | null;

  ram_total_bytes: number;
  ram_available_bytes: number;

  cgroup_memory_limit_bytes: number | null;

  gpu_status: "available" | "unknown";

  gpus: GPUInfo[];
  gpu_message: string | null;
}


export interface ModelDownloadRequest {
  model_id: string;
}


export interface ModelDownload {
  id: string;
  model_id: string;
  model_name: string;

  provider: ModelProvider;
  status: DownloadStatus;

  message: string;
  progress: number | null;

  downloaded_bytes: number | null;
  total_bytes: number | null;

  started_at: string;
  completed_at: string | null;

  error: string | null;
  history_error: string | null;
}


export interface ModelConfiguration {
  stt_model: string;
  llm_model: string;

  source_language: string;
  target_language: string;
}


export interface ModelStatusResponse {
  status: ModelRuntimeStatus;

  configuration: ModelConfiguration | null;

  metrics: Record<string, unknown> | null;

  error: string | null;
  cached?: boolean;
}


export interface ModelDeleteResponse {
  model_id: string;
  status: "missing";
  message: string;
}