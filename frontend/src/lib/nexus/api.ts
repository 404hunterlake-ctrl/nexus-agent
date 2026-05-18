// ============================================================================
// NEXUS API Client — Mock API for frontend development
// ============================================================================

import type {
  Agent,
  AIModel,
  APIKey,
  ChatMessage,
  ChatSession,
  CostEntry,
  KeyDetection,
  MicroAgent,
  MicroAgentRun,
  RoutingRule,
  StorageFile,
  Swarm,
  SystemStats,
  TaskHistory,
} from "./types";

const API_BASE = "/api";
const CORE_PORT = "8080";

async function fetchApi<T>(endpoint: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE}${endpoint}?XTransformPort=${CORE_PORT}`;
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) throw new Error(`API Error: ${res.status} ${res.statusText}`);
  return res.json();
}

// ---- Agents ----
export async function getAgents(): Promise<Agent[]> {
  return fetchApi("/agents");
}

export async function getAgent(id: string): Promise<Agent> {
  return fetchApi(`/agents/${id}`);
}

export async function triggerAgentAction(agentId: string, action: string): Promise<void> {
  return fetchApi(`/agents/${agentId}/action`, {
    method: "POST",
    body: JSON.stringify({ action }),
  });
}

// ---- Chat ----
export async function getChatSessions(): Promise<ChatSession[]> {
  return fetchApi("/chat/sessions");
}

export async function getChatSession(id: string): Promise<ChatSession> {
  return fetchApi(`/chat/sessions/${id}`);
}

export async function sendMessage(sessionId: string, content: string, attachments?: string[]): Promise<ChatMessage> {
  return fetchApi(`/chat/sessions/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify({ content, attachments }),
  });
}

export async function createChatSession(title: string): Promise<ChatSession> {
  return fetchApi("/chat/sessions", {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

// ---- Swarms ----
export async function getSwarms(): Promise<Swarm[]> {
  return fetchApi("/swarms");
}

// ---- Models ----
export async function getModels(): Promise<AIModel[]> {
  return fetchApi("/models");
}

export async function getRoutingRules(): Promise<RoutingRule[]> {
  return fetchApi("/models/routes");
}

export async function updateRoutingRule(rule: RoutingRule): Promise<RoutingRule> {
  return fetchApi(`/models/routes/${rule.id}`, {
    method: "PUT",
    body: JSON.stringify(rule),
  });
}

// ---- Storage ----
export async function getStorageFiles(parentId?: string): Promise<StorageFile[]> {
  const query = parentId ? `&parentId=${parentId}` : "";
  return fetchApi(`/storage/files${query}`);
}

export async function uploadFile(file: File, parentId?: string): Promise<StorageFile> {
  const formData = new FormData();
  formData.append("file", file);
  if (parentId) formData.append("parentId", parentId);
  const url = `${API_BASE}/storage/upload?XTransformPort=${CORE_PORT}`;
  const res = await fetch(url, { method: "POST", body: formData });
  if (!res.ok) throw new Error("Upload failed");
  return res.json();
}

export async function deleteFile(fileId: string): Promise<void> {
  return fetchApi(`/storage/files/${fileId}`, { method: "DELETE" });
}

export async function searchFiles(query: string): Promise<StorageFile[]> {
  return fetchApi(`/storage/search?q=${encodeURIComponent(query)}`);
}

// ---- Vault ----
export async function getVaultKeys(): Promise<APIKey[]> {
  return fetchApi("/vault/keys");
}

export async function detectKeys(text: string): Promise<KeyDetection[]> {
  return fetchApi("/vault/detect", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export async function storeKeys(keys: KeyDetection[], rawText: string): Promise<APIKey[]> {
  return fetchApi("/vault/keys", {
    method: "POST",
    body: JSON.stringify({ keys, rawText }),
  });
}

export async function verifyKey(keyId: string): Promise<{ valid: boolean }> {
  return fetchApi(`/vault/keys/${keyId}/verify`, { method: "POST" });
}

export async function deleteKey(keyId: string): Promise<void> {
  return fetchApi(`/vault/keys/${keyId}`, { method: "DELETE" });
}

// ---- Micro Agents ----
export async function getMicroAgents(): Promise<MicroAgent[]> {
  return fetchApi("/micro-agents");
}

export async function createMicroAgent(agent: Partial<MicroAgent>): Promise<MicroAgent> {
  return fetchApi("/micro-agents", {
    method: "POST",
    body: JSON.stringify(agent),
  });
}

export async function toggleMicroAgent(agentId: string, enabled: boolean): Promise<void> {
  return fetchApi(`/micro-agents/${agentId}/toggle`, {
    method: "POST",
    body: JSON.stringify({ enabled }),
  });
}

export async function startMicroAgent(agentId: string): Promise<void> {
  return fetchApi(`/micro-agents/${agentId}/start`, { method: "POST" });
}

export async function stopMicroAgent(agentId: string): Promise<void> {
  return fetchApi(`/micro-agents/${agentId}/stop`, { method: "POST" });
}

export async function getMicroAgentRuns(agentId: string): Promise<MicroAgentRun[]> {
  return fetchApi(`/micro-agents/${agentId}/runs`);
}

// ---- Dashboard ----
export async function getSystemStats(): Promise<SystemStats> {
  return fetchApi("/stats");
}

export async function getTaskHistory(limit?: number): Promise<TaskHistory[]> {
  const query = limit ? `&limit=${limit}` : "";
  return fetchApi(`/stats/tasks${query}`);
}

export async function getCostHistory(days?: number): Promise<CostEntry[]> {
  const query = days ? `&days=${days}` : "";
  return fetchApi(`/stats/costs${query}`);
}
