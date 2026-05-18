// ============================================================================
// NEXUS Multi-AI Agent Platform — Main Page (SPA)
// ============================================================================

"use client";

import { useState } from "react";
import type { NavPage } from "@/lib/nexus/types";
import { NexusSidebar } from "@/components/nexus/sidebar";
import { DashboardView } from "@/components/nexus/dashboard-view";
import { ChatView } from "@/components/nexus/chat-view";
import { StorageView } from "@/components/nexus/storage-view";
import { VaultView } from "@/components/nexus/vault-view";
import { ModelsView } from "@/components/nexus/models-view";
import { AgentsView } from "@/components/nexus/agents-view";
import { MicroAgentsView } from "@/components/nexus/micro-view";
import { useAgents } from "@/hooks/use-agents";
import { useModels } from "@/hooks/use-models";
import { useWebSocket } from "@/hooks/use-websocket";

export default function NexusApp() {
  const [activePage, setActivePage] = useState<NavPage>("dashboard");
  const { agents, triggerAction } = useAgents();
  const { models } = useModels();
  const { connected: wsConnected } = useWebSocket();

  const renderPage = () => {
    switch (activePage) {
      case "dashboard":
        return <DashboardView agents={agents} models={models} />;
      case "chat":
        return <ChatView />;
      case "storage":
        return <StorageView />;
      case "vault":
        return <VaultView />;
      case "models":
        return <ModelsView models={models} />;
      case "agents":
        return <AgentsView agents={agents} onTriggerAction={triggerAction} />;
      case "micro":
        return <MicroAgentsView />;
      default:
        return <DashboardView agents={agents} models={models} />;
    }
  };

  return (
    <div className="flex h-screen overflow-hidden bg-background">
      <NexusSidebar
        activePage={activePage}
        onNavigate={setActivePage}
        wsConnected={wsConnected}
      />
      <main className="flex-1 overflow-y-auto custom-scrollbar">
        <div className="p-6 h-full">
          {activePage === "chat" ? (
            renderPage()
          ) : (
            renderPage()
          )}
        </div>
      </main>
    </div>
  );
}
