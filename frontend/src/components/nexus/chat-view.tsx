// ============================================================================
// Chat View — Full conversation interface with NEXUS agent
// ============================================================================

"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { cn } from "@/lib/utils";
import type { ChatMessage as ChatMessageType } from "@/lib/nexus/types";
import { ChatMessage } from "@/components/nexus/chat-message";
import { ChatInput } from "@/components/nexus/chat-input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { ScrollArea } from "@/components/ui/scroll-area";
import {
  MessageSquare,
  Plus,
  Clock,
  Trash2,
  Bot,
} from "lucide-react";

// Mock chat sessions
const MOCK_SESSIONS = [
  { id: "s1", title: "Market analysis for Q2", updatedAt: new Date(Date.now() - 600000).toISOString() },
  { id: "s2", title: "Code review: auth module", updatedAt: new Date(Date.now() - 3600000).toISOString() },
  { id: "s3", title: "Research: competitor pricing", updatedAt: new Date(Date.now() - 86400000).toISOString() },
];

const MOCK_MESSAGES: ChatMessageType[] = [
  {
    id: "m1",
    role: "system",
    content: "Welcome to NEXUS. I'm your multi-AI orchestration assistant. I can coordinate multiple agents to handle complex tasks. How can I help you today?",
    timestamp: new Date(Date.now() - 3000000).toISOString(),
  },
  {
    id: "m2",
    role: "user",
    content: "Can you analyze the current market trends for AI development tools and create a summary report?",
    timestamp: new Date(Date.now() - 2900000).toISOString(),
  },
  {
    id: "m3",
    role: "agent",
    content: "I'll coordinate a research swarm for this task. Let me break this down:\n\n1. **DeepSearch** will gather current market data on AI development tools\n2. **DataLens** will analyze the trends and create visualizations\n3. **Scribe** will compile the final report\n\nStarting the swarm now...",
    agentId: "agent-1",
    agentName: "Orchestrator",
    model: "gpt-4o",
    timestamp: new Date(Date.now() - 2800000).toISOString(),
  },
  {
    id: "m4",
    role: "agent",
    content: "I've found 47 relevant articles and reports from the past 30 days. Key data points:\n\n- AI code assistants market grew **42% YoY**\n- Enterprise adoption of AI agents increased from 15% to 38%\n- Top concerns: data privacy (67%), accuracy (54%), vendor lock-in (43%)\n\nPassing data to DataLens for trend analysis.",
    agentId: "agent-3",
    agentName: "DeepSearch",
    model: "gemini-2.0-flash",
    timestamp: new Date(Date.now() - 1800000).toISOString(),
  },
  {
    id: "m5",
    role: "agent",
    content: "Here's the trend analysis based on the research data:\n\n```python\nimport matplotlib.pyplot as plt\nimport numpy as np\n\n# Market growth data\nquarters = ['Q1-24', 'Q2-24', 'Q3-24', 'Q4-24', 'Q1-25']\ngrowth = [2.1, 2.8, 3.5, 4.2, 5.1]  # in billions\n\nplt.figure(figsize=(10, 6))\nplt.plot(quarters, growth, marker='o')\nplt.title('AI Dev Tools Market Growth')\nplt.ylabel('Market Size ($B)')\nplt.show()\n```\n\nThe market is on track to reach **$8.2B by end of 2025**. The strongest growth segments are AI-powered code review (+67%) and autonomous testing (+55%).",
    agentId: "agent-5",
    agentName: "DataLens",
    model: "llama-3.3-70b",
    timestamp: new Date(Date.now() - 1200000).toISOString(),
  },
  {
    id: "m6",
    role: "agent",
    content: "## Market Analysis Report: AI Development Tools\n\n### Executive Summary\nThe AI development tools market continues its rapid expansion, with a **42% year-over-year growth** driven by enterprise adoption of AI agents and code assistants.\n\n### Key Findings\n1. **Market Size**: Projected to reach $8.2B by end of 2025\n2. **Fastest Segments**: AI code review (+67%), autonomous testing (+55%)\n3. **Enterprise Adoption**: Increased from 15% to 38% in 12 months\n4. **Top Concerns**: Data privacy (67%), accuracy (54%), vendor lock-in (43%)\n\n### Recommendations\n- Invest in **multi-agent orchestration** platforms\n- Prioritize **data privacy** features in product development\n- Focus on **accuracy benchmarks** for competitive differentiation\n\nThe full report with visualizations has been saved to your AI Storage Drive.",
    agentId: "agent-4",
    agentName: "Scribe",
    model: "gpt-4o-mini",
    timestamp: new Date(Date.now() - 600000).toISOString(),
  },
];

export function ChatView() {
  const [messages, setMessages] = useState<ChatMessageType[]>(MOCK_MESSAGES);
  const [activeSession, setActiveSession] = useState("s1");
  const [isStreaming, setIsStreaming] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to bottom
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = useCallback(
    (content: string, attachments?: string[]) => {
      // Add user message
      const userMsg: ChatMessageType = {
        id: `msg-${Date.now()}`,
        role: "user",
        content,
        timestamp: new Date().toISOString(),
        attachments: attachments?.map((id) => ({
          id,
          name: `file-${id}`,
          type: "application/octet-stream",
          size: 0,
          url: "",
        })),
      };
      setMessages((prev) => [...prev, userMsg]);

      // Simulate agent response
      setIsStreaming(true);
      const streamMsg: ChatMessageType = {
        id: `msg-${Date.now() + 1}`,
        role: "agent",
        content: "",
        agentId: "agent-1",
        agentName: "Orchestrator",
        model: "gpt-4o",
        timestamp: new Date().toISOString(),
        isStreaming: true,
      };
      setMessages((prev) => [...prev, streamMsg]);

      // Simulate streaming
      const responseText =
        "I'll process your request and coordinate the appropriate agents. Let me analyze the best approach for this task...\n\nBased on the complexity, I'll route this through the following agents:\n1. **CodeForge** for implementation\n2. **Sentinel** for review\n\nStarting the task pipeline now.";
      let charIndex = 0;

      const streamInterval = setInterval(() => {
        charIndex += 3;
        if (charIndex >= responseText.length) {
          charIndex = responseText.length;
          clearInterval(streamInterval);
          setIsStreaming(false);
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamMsg.id
                ? { ...m, content: responseText, isStreaming: false }
                : m
            )
          );
        } else {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === streamMsg.id
                ? { ...m, content: responseText.slice(0, charIndex) }
                : m
            )
          );
        }
      }, 30);
    },
    []
  );

  return (
    <div className="flex h-full gap-0">
      {/* Session Sidebar */}
      <div className="w-64 border-r border-border flex flex-col shrink-0">
        <div className="p-3 border-b border-border">
          <Button variant="outline" size="sm" className="w-full gap-2 text-xs">
            <Plus className="h-3.5 w-3.5" />
            New Chat
          </Button>
        </div>
        <div className="flex-1 overflow-y-auto custom-scrollbar p-2 space-y-1">
          {MOCK_SESSIONS.map((session) => (
            <button
              key={session.id}
              className={cn(
                "w-full text-left px-3 py-2.5 rounded-lg transition-colors",
                activeSession === session.id
                  ? "bg-primary/10 text-primary"
                  : "hover:bg-muted/50 text-foreground"
              )}
              onClick={() => setActiveSession(session.id)}
            >
              <div className="flex items-center gap-2">
                <MessageSquare className="h-3.5 w-3.5 shrink-0" />
                <span className="text-sm truncate">{session.title}</span>
              </div>
              <div className="text-[10px] text-muted-foreground mt-1 ml-5.5">
                {new Date(session.updatedAt).toLocaleDateString()}
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Chat Area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <div className="h-12 border-b border-border flex items-center px-4 gap-3 shrink-0">
          <Bot className="h-4 w-4 text-primary" />
          <span className="text-sm font-medium">NEXUS Agent Chat</span>
          <Badge variant="outline" className="text-[10px] h-4 px-1.5">
            Multi-Agent
          </Badge>
          <div className="flex-1" />
          <Badge variant="secondary" className="text-[10px] h-4 px-1.5 font-mono">
            gpt-4o
          </Badge>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto custom-scrollbar">
          {messages.map((message) => (
            <ChatMessage key={message.id} message={message} />
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Input */}
        <ChatInput onSend={handleSend} disabled={isStreaming} />
      </div>
    </div>
  );
}
