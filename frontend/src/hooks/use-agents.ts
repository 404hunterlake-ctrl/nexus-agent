// ============================================================================
// useAgents — React hook for agent data with WebSocket updates
// ============================================================================

"use client";

import { useReducer, useCallback } from "react";
import type { Agent, AgentStatus } from "@/lib/nexus/types";

// Mock data for development
const MOCK_AGENTS: Agent[] = [
  {
    id: "agent-1",
    name: "Orchestrator",
    type: "orchestrator",
    status: "working",
    currentTask: "Coordinating research swarm for market analysis",
    trustScore: 0.92,
    trustBreakdown: { codeGeneration: 0.95, codeReview: 0.90, fileAccess: 0.88, networkAccess: 0.85, dataHandling: 0.93 },
    lastActive: new Date().toISOString(),
    model: "gpt-4o",
    description: "Main orchestration agent that coordinates tasks across the swarm",
  },
  {
    id: "agent-2",
    name: "CodeForge",
    type: "coder",
    status: "idle",
    trustScore: 0.88,
    trustBreakdown: { codeGeneration: 0.92, codeReview: 0.85, fileAccess: 0.90, networkAccess: 0.70, dataHandling: 0.88 },
    lastActive: new Date(Date.now() - 300000).toISOString(),
    model: "claude-3.5-sonnet",
    description: "Primary code generation and review agent",
  },
  {
    id: "agent-3",
    name: "DeepSearch",
    type: "researcher",
    status: "working",
    currentTask: "Analyzing competitor pricing strategies",
    trustScore: 0.85,
    trustBreakdown: { codeGeneration: 0.70, codeReview: 0.75, fileAccess: 0.80, networkAccess: 0.95, dataHandling: 0.82 },
    lastActive: new Date().toISOString(),
    model: "gemini-2.0-flash",
    description: "Research and web analysis agent with deep search capabilities",
  },
  {
    id: "agent-4",
    name: "Scribe",
    type: "writer",
    status: "idle",
    trustScore: 0.90,
    trustBreakdown: { codeGeneration: 0.60, codeReview: 0.80, fileAccess: 0.85, networkAccess: 0.65, dataHandling: 0.90 },
    lastActive: new Date(Date.now() - 600000).toISOString(),
    model: "gpt-4o-mini",
    description: "Documentation and content generation agent",
  },
  {
    id: "agent-5",
    name: "DataLens",
    type: "analyst",
    status: "failed",
    trustScore: 0.78,
    trustBreakdown: { codeGeneration: 0.72, codeReview: 0.68, fileAccess: 0.90, networkAccess: 0.80, dataHandling: 0.95 },
    lastActive: new Date(Date.now() - 1200000).toISOString(),
    model: "llama-3.3-70b",
    description: "Data analysis and visualization agent",
  },
  {
    id: "agent-6",
    name: "Sentinel",
    type: "reviewer",
    status: "idle",
    trustScore: 0.94,
    trustBreakdown: { codeGeneration: 0.85, codeReview: 0.98, fileAccess: 0.92, networkAccess: 0.75, dataHandling: 0.96 },
    lastActive: new Date(Date.now() - 1800000).toISOString(),
    model: "claude-3.5-sonnet",
    description: "Code review and security audit agent",
  },
];

type AgentAction =
  | { type: "SET_STATUS"; agentId: string; status: AgentStatus; currentTask?: string }
  | { type: "TRIGGER_ACTION"; agentId: string; action: string };

function agentReducer(state: Agent[], action: AgentAction): Agent[] {
  switch (action.type) {
    case "SET_STATUS":
      return state.map((a) =>
        a.id === action.agentId
          ? { ...a, status: action.status, currentTask: action.currentTask, lastActive: new Date().toISOString() }
          : a
      );
    case "TRIGGER_ACTION":
      return state.map((a) =>
        a.id === action.agentId ? { ...a, status: "working" as AgentStatus, currentTask: action.action } : a
      );
    default:
      return state;
  }
}

export function useAgents() {
  const [agents, dispatch] = useReducer(agentReducer, MOCK_AGENTS);

  const updateAgentStatus = useCallback((agentId: string, status: AgentStatus, currentTask?: string) => {
    dispatch({ type: "SET_STATUS", agentId, status, currentTask });
  }, []);

  const triggerAction = useCallback((agentId: string, action: string) => {
    dispatch({ type: "TRIGGER_ACTION", agentId, action });
  }, []);

  return { agents, updateAgentStatus, triggerAction };
}
