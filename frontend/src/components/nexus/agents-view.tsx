// ============================================================================
// Agents View — Agent management
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import type { Agent } from "@/lib/nexus/types";
import { AgentCard } from "@/components/nexus/agent-card";
import { TrustMeter } from "@/components/nexus/trust-meter";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Bot,
  Search,
  Play,
  Users,
  Activity,
  AlertTriangle,
  LayoutGrid,
  List,
} from "lucide-react";

interface AgentsViewProps {
  agents: Agent[];
  onTriggerAction: (agentId: string, action: string) => void;
}

export function AgentsView({ agents, onTriggerAction }: AgentsViewProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [triggerDialog, setTriggerDialog] = useState<string | null>(null);
  const [actionInput, setActionInput] = useState("");

  const workingAgents = agents.filter((a) => a.status === "working");
  const idleAgents = agents.filter((a) => a.status === "idle");
  const failedAgents = agents.filter((a) => a.status === "failed");

  const filteredAgents = searchQuery
    ? agents.filter(
        (a) =>
          a.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
          a.type.toLowerCase().includes(searchQuery.toLowerCase()) ||
          a.description.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : agents;

  const handleTrigger = useCallback(
    (agentId: string) => {
      if (actionInput.trim()) {
        onTriggerAction(agentId, actionInput.trim());
        setTriggerDialog(null);
        setActionInput("");
      }
    },
    [actionInput, onTriggerAction]
  );

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Bot className="h-6 w-6 text-primary" />
            Agents
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Monitor and manage your AI agents
          </p>
        </div>
        <div className="flex items-center gap-3">
          {/* Status Summary */}
          <div className="flex items-center gap-2 text-xs">
            <div className="flex items-center gap-1">
              <Activity className="h-3 w-3 text-primary" />
              <span>{workingAgents.length} active</span>
            </div>
            <div className="flex items-center gap-1">
              <Users className="h-3 w-3 text-muted-foreground" />
              <span>{idleAgents.length} idle</span>
            </div>
            {failedAgents.length > 0 && (
              <div className="flex items-center gap-1">
                <AlertTriangle className="h-3 w-3 text-destructive" />
                <span className="text-destructive">{failedAgents.length} failed</span>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex items-center gap-3">
        <div className="relative flex-1 max-w-xs">
          <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
          <Input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search agents..."
            className="pl-8 h-8 text-xs"
          />
        </div>
        <Button
          variant="ghost"
          size="icon"
          className={viewMode === "grid" ? "bg-muted" : ""}
          onClick={() => setViewMode("grid")}
        >
          <LayoutGrid className="h-4 w-4" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          className={viewMode === "list" ? "bg-muted" : ""}
          onClick={() => setViewMode("list")}
        >
          <List className="h-4 w-4" />
        </Button>
      </div>

      {/* Agent Grid/List */}
      {viewMode === "grid" ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredAgents.map((agent) => (
            <div key={agent.id} className="relative">
              <AgentCard
                agent={agent}
                onTriggerAction={(id) => setTriggerDialog(id)}
              />
            </div>
          ))}
        </div>
      ) : (
        <Card className="border-border">
          <CardContent className="p-0">
            <div className="divide-y divide-border">
              {filteredAgents.map((agent) => (
                <div
                  key={agent.id}
                  className="flex items-center gap-4 px-4 py-3 hover:bg-muted/30 transition-colors"
                >
                  <div
                    className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                      agent.status === "working"
                        ? "bg-primary/10"
                        : agent.status === "failed"
                        ? "bg-destructive/10"
                        : "bg-muted"
                    }`}
                  >
                    <Bot
                      className={`h-4 w-4 ${
                        agent.status === "working"
                          ? "text-primary"
                          : agent.status === "failed"
                          ? "text-destructive"
                          : "text-muted-foreground"
                      }`}
                    />
                  </div>

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-medium text-sm">{agent.name}</span>
                      <Badge variant="outline" className="text-[10px] h-4 px-1.5">
                        {agent.type}
                      </Badge>
                      {agent.status === "working" && (
                        <Badge className="text-[10px] h-4 px-1.5 bg-primary/10 text-primary border-0">
                          Working
                        </Badge>
                      )}
                      {agent.status === "failed" && (
                        <Badge variant="destructive" className="text-[10px] h-4 px-1.5">
                          Failed
                        </Badge>
                      )}
                    </div>
                    <p className="text-xs text-muted-foreground truncate mt-0.5">
                      {agent.currentTask || agent.description}
                    </p>
                  </div>

                  <div className="w-32 shrink-0">
                    <div className="flex items-center justify-between text-xs mb-1">
                      <span className="text-muted-foreground">Trust</span>
                      <span className="font-mono">{(agent.trustScore * 100).toFixed(0)}%</span>
                    </div>
                    <TrustMeter score={agent.trustScore} size="sm" />
                  </div>

                  {agent.model && (
                    <Badge variant="secondary" className="text-[10px] h-4 px-1.5 font-mono shrink-0">
                      {agent.model}
                    </Badge>
                  )}

                  {agent.status === "idle" && (
                    <Button
                      variant="outline"
                      size="sm"
                      className="h-7 gap-1.5 text-xs shrink-0"
                      onClick={() => setTriggerDialog(agent.id)}
                    >
                      <Play className="h-3 w-3" />
                      Trigger
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Trust Breakdown Dialog */}
      {filteredAgents.map((agent) => (
        <Dialog
          key={`dialog-${agent.id}`}
          open={triggerDialog === agent.id}
          onOpenChange={(open) => {
            if (!open) setTriggerDialog(null);
          }}
        >
          <DialogContent className="max-w-md">
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Bot className="h-5 w-5 text-primary" />
                Trigger {agent.name}
              </DialogTitle>
            </DialogHeader>

            <div className="space-y-4">
              <div>
                <h4 className="text-sm font-medium mb-2">Trust Breakdown</h4>
                <div className="space-y-2">
                  {Object.entries(agent.trustBreakdown).map(([key, value]) => (
                    <div key={key} className="flex items-center gap-3">
                      <span className="text-xs text-muted-foreground w-28 capitalize">
                        {key.replace(/([A-Z])/g, " $1").trim()}
                      </span>
                      <div className="flex-1">
                        <TrustMeter score={value} size="sm" />
                      </div>
                      <span className="text-xs font-mono w-10 text-right">
                        {(value * 100).toFixed(0)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <label className="text-sm font-medium">Action</label>
                <Input
                  value={actionInput}
                  onChange={(e) => setActionInput(e.target.value)}
                  placeholder="Describe the task to assign..."
                  className="mt-1.5"
                />
              </div>

              <Button
                className="w-full gap-2"
                onClick={() => handleTrigger(agent.id)}
                disabled={!actionInput.trim()}
              >
                <Play className="h-4 w-4" />
                Start Task
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      ))}
    </div>
  );
}
