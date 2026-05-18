// ============================================================================
// useModels — React hook for model data
// ============================================================================

"use client";

import { useReducer, useCallback } from "react";
import type { AIModel, ModelStatus } from "@/lib/nexus/types";

// Mock data for development
const MOCK_MODELS: AIModel[] = [
  {
    id: "gpt-4o",
    name: "GPT-4o",
    provider: "OpenAI",
    status: "available",
    freeTierWindow: { startHour: 18, endHour: 6, timezone: "UTC", maxRequests: 50, usedRequests: 12 },
    rateLimit: { requestsPerMinute: 60, tokensPerMinute: 150000, currentRpm: 8, currentTpm: 24000 },
    costPerToken: 0.00003,
    totalUsage: 1240000,
    capabilities: ["chat", "code", "analysis", "vision"],
  },
  {
    id: "gpt-4o-mini",
    name: "GPT-4o Mini",
    provider: "OpenAI",
    status: "available",
    freeTierWindow: { startHour: 0, endHour: 24, timezone: "UTC", maxRequests: 200, usedRequests: 89 },
    rateLimit: { requestsPerMinute: 120, tokensPerMinute: 200000, currentRpm: 15, currentTpm: 45000 },
    costPerToken: 0.000005,
    totalUsage: 3500000,
    capabilities: ["chat", "code", "analysis"],
  },
  {
    id: "claude-3.5-sonnet",
    name: "Claude 3.5 Sonnet",
    provider: "Anthropic",
    status: "available",
    freeTierWindow: { startHour: 20, endHour: 8, timezone: "UTC", maxRequests: 30, usedRequests: 22 },
    rateLimit: { requestsPerMinute: 50, tokensPerMinute: 100000, currentRpm: 5, currentTpm: 18000 },
    costPerToken: 0.000025,
    totalUsage: 890000,
    capabilities: ["chat", "code", "analysis", "vision"],
  },
  {
    id: "gemini-2.0-flash",
    name: "Gemini 2.0 Flash",
    provider: "Google",
    status: "available",
    freeTierWindow: { startHour: 0, endHour: 24, timezone: "UTC", maxRequests: 300, usedRequests: 156 },
    rateLimit: { requestsPerMinute: 100, tokensPerMinute: 250000, currentRpm: 22, currentTpm: 67000 },
    costPerToken: 0.000001,
    totalUsage: 5600000,
    capabilities: ["chat", "code", "analysis", "vision", "audio"],
  },
  {
    id: "llama-3.3-70b",
    name: "Llama 3.3 70B",
    provider: "Meta (via Groq)",
    status: "rate_limited",
    freeTierWindow: { startHour: 0, endHour: 24, timezone: "UTC", maxRequests: 100, usedRequests: 100 },
    rateLimit: { requestsPerMinute: 30, tokensPerMinute: 80000, currentRpm: 30, currentTpm: 78000 },
    costPerToken: 0.0,
    totalUsage: 2100000,
    capabilities: ["chat", "code", "analysis"],
  },
  {
    id: "deepseek-v3",
    name: "DeepSeek V3",
    provider: "DeepSeek",
    status: "available",
    freeTierWindow: { startHour: 14, endHour: 22, timezone: "UTC", maxRequests: 40, usedRequests: 8 },
    rateLimit: { requestsPerMinute: 40, tokensPerMinute: 120000, currentRpm: 3, currentTpm: 9000 },
    costPerToken: 0.000002,
    totalUsage: 670000,
    capabilities: ["chat", "code", "analysis"],
  },
  {
    id: "mistral-large",
    name: "Mistral Large",
    provider: "Mistral",
    status: "offline",
    freeTierWindow: undefined,
    rateLimit: { requestsPerMinute: 0, tokensPerMinute: 0, currentRpm: 0, currentTpm: 0 },
    costPerToken: 0.00002,
    totalUsage: 230000,
    capabilities: ["chat", "code", "analysis"],
  },
];

type ModelAction =
  | { type: "SET_STATUS"; modelId: string; status: ModelStatus };

function modelReducer(state: AIModel[], action: ModelAction): AIModel[] {
  switch (action.type) {
    case "SET_STATUS":
      return state.map((m) =>
        m.id === action.modelId ? { ...m, status: action.status } : m
      );
    default:
      return state;
  }
}

export function useModels() {
  const [models, dispatch] = useReducer(modelReducer, MOCK_MODELS);

  const updateModelStatus = useCallback((modelId: string, status: ModelStatus) => {
    dispatch({ type: "SET_STATUS", modelId, status });
  }, []);

  return { models, updateModelStatus };
}
