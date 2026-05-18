// ============================================================================
// Micro Agents View — Micro agent management
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import type { MicroAgent } from "@/lib/nexus/types";
import { MicroAgentCard } from "@/components/nexus/micro-agent-card";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import {
  Zap,
  Plus,
  Search,
  Activity,
  Clock,
  AlertTriangle,
} from "lucide-react";

// Mock micro agents
const INITIAL_MICRO_AGENTS: MicroAgent[] = [
  {
    id: "ma1",
    name: "Daily Digest",
    description: "Generates a daily summary of all agent activities and key metrics",
    status: "running",
    enabled: true,
    schedule: "cron",
    scheduleValue: "0 8 * * *",
    lastRun: new Date(Date.now() - 7200000).toISOString(),
    nextRun: new Date(Date.now() + 28800000).toISOString(),
    runCount: 47,
    errorCount: 1,
  },
  {
    id: "ma2",
    name: "Key Validator",
    description: "Periodically verifies all stored API keys are still valid",
    status: "running",
    enabled: true,
    schedule: "interval",
    scheduleValue: "6h",
    lastRun: new Date(Date.now() - 14400000).toISOString(),
    nextRun: new Date(Date.now() + 7200000).toISOString(),
    runCount: 128,
    errorCount: 3,
  },
  {
    id: "ma3",
    name: "Storage Cleanup",
    description: "Removes temporary files older than 30 days from AI Storage Drive",
    status: "stopped",
    enabled: true,
    schedule: "cron",
    scheduleValue: "0 2 * * 0",
    lastRun: new Date(Date.now() - 604800000).toISOString(),
    runCount: 8,
    errorCount: 0,
  },
  {
    id: "ma4",
    name: "Model Monitor",
    description: "Monitors model availability and alerts on outages or rate limit changes",
    status: "running",
    enabled: true,
    schedule: "interval",
    scheduleValue: "15m",
    lastRun: new Date(Date.now() - 600000).toISOString(),
    nextRun: new Date(Date.now() + 300000).toISOString(),
    runCount: 892,
    errorCount: 12,
    lastError: "Failed to ping Mistral API: connection timeout",
  },
  {
    id: "ma5",
    name: "Trust Recalculator",
    description: "Recalculates trust scores for all agents based on recent activity",
    status: "stopped",
    enabled: false,
    schedule: "cron",
    scheduleValue: "0 0 * * 1",
    lastRun: new Date(Date.now() - 1209600000).toISOString(),
    runCount: 4,
    errorCount: 0,
  },
  {
    id: "ma6",
    name: "Log Archiver",
    description: "Archives old task logs to long-term storage",
    status: "error",
    enabled: true,
    schedule: "cron",
    scheduleValue: "0 3 * * *",
    lastRun: new Date(Date.now() - 86400000).toISOString(),
    runCount: 30,
    errorCount: 5,
    lastError: "Insufficient storage space: archive failed",
  },
];

export function MicroAgentsView() {
  const [agents, setAgents] = useState<MicroAgent[]>(INITIAL_MICRO_AGENTS);
  const [searchQuery, setSearchQuery] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [newAgent, setNewAgent] = useState({
    name: "",
    description: "",
    schedule: "cron" as MicroAgent["schedule"],
    scheduleValue: "",
  });

  const filteredAgents = searchQuery
    ? agents.filter(
        (a) =>
          a.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
          a.description.toLowerCase().includes(searchQuery.toLowerCase())
      )
    : agents;

  const handleToggle = useCallback((agentId: string, enabled: boolean) => {
    setAgents((prev) =>
      prev.map((a) =>
        a.id === agentId
          ? {
              ...a,
              enabled,
              status: enabled && a.status === "stopped" ? "stopped" : a.status,
            }
          : a
      )
    );
  }, []);

  const handleStart = useCallback((agentId: string) => {
    setAgents((prev) =>
      prev.map((a) =>
        a.id === agentId ? { ...a, status: "running", lastRun: new Date().toISOString() } : a
      )
    );
  }, []);

  const handleStop = useCallback((agentId: string) => {
    setAgents((prev) =>
      prev.map((a) => (a.id === agentId ? { ...a, status: "stopped" } : a))
    );
  }, []);

  const handleCreate = useCallback(() => {
    if (!newAgent.name.trim()) return;
    const agent: MicroAgent = {
      id: `ma-${Date.now()}`,
      name: newAgent.name,
      description: newAgent.description,
      status: "stopped",
      enabled: true,
      schedule: newAgent.schedule,
      scheduleValue: newAgent.scheduleValue,
      runCount: 0,
      errorCount: 0,
    };
    setAgents((prev) => [...prev, agent]);
    setCreateOpen(false);
    setNewAgent({ name: "", description: "", schedule: "cron", scheduleValue: "" });
  }, [newAgent]);

  const runningCount = agents.filter((a) => a.status === "running").length;
  const totalErrors = agents.reduce((sum, a) => sum + a.errorCount, 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <Zap className="h-6 w-6 text-primary" />
            Micro Agents
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            Scheduled tasks and automated workflows
          </p>
        </div>
        <Dialog open={createOpen} onOpenChange={setCreateOpen}>
          <DialogTrigger asChild>
            <Button size="sm" className="gap-2">
              <Plus className="h-3.5 w-3.5" />
              Create Agent
            </Button>
          </DialogTrigger>
          <DialogContent>
            <DialogHeader>
              <DialogTitle className="flex items-center gap-2">
                <Zap className="h-5 w-5 text-primary" />
                Create Micro Agent
              </DialogTitle>
            </DialogHeader>
            <div className="space-y-4">
              <div>
                <Label>Name</Label>
                <Input
                  value={newAgent.name}
                  onChange={(e) => setNewAgent((p) => ({ ...p, name: e.target.value }))}
                  placeholder="e.g., Daily Report Generator"
                  className="mt-1.5"
                />
              </div>
              <div>
                <Label>Description</Label>
                <Textarea
                  value={newAgent.description}
                  onChange={(e) => setNewAgent((p) => ({ ...p, description: e.target.value }))}
                  placeholder="What does this agent do?"
                  className="mt-1.5"
                  rows={3}
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <Label>Schedule Type</Label>
                  <Select
                    value={newAgent.schedule}
                    onValueChange={(v) =>
                      setNewAgent((p) => ({ ...p, schedule: v as MicroAgent["schedule"] }))
                    }
                  >
                    <SelectTrigger className="mt-1.5">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="cron">Cron</SelectItem>
                      <SelectItem value="interval">Interval</SelectItem>
                      <SelectItem value="webhook">Webhook</SelectItem>
                      <SelectItem value="manual">Manual</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                <div>
                  <Label>Schedule Value</Label>
                  <Input
                    value={newAgent.scheduleValue}
                    onChange={(e) => setNewAgent((p) => ({ ...p, scheduleValue: e.target.value }))}
                    placeholder={newAgent.schedule === "cron" ? "0 8 * * *" : "6h"}
                    className="mt-1.5"
                  />
                </div>
              </div>
              <Button className="w-full" onClick={handleCreate} disabled={!newAgent.name.trim()}>
                Create Agent
              </Button>
            </div>
          </DialogContent>
        </Dialog>
      </div>

      {/* Stats Row */}
      <div className="grid grid-cols-3 gap-4">
        <Card className="border-border">
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-primary/10 flex items-center justify-center">
              <Activity className="h-4 w-4 text-primary" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Running</p>
              <p className="text-lg font-bold font-mono">{runningCount}</p>
            </div>
          </CardContent>
        </Card>
        <Card className="border-border">
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-muted flex items-center justify-center">
              <Clock className="h-4 w-4 text-muted-foreground" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Total Agents</p>
              <p className="text-lg font-bold font-mono">{agents.length}</p>
            </div>
          </CardContent>
        </Card>
        <Card className="border-border">
          <CardContent className="p-4 flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-destructive/10 flex items-center justify-center">
              <AlertTriangle className="h-4 w-4 text-destructive" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Total Errors</p>
              <p className="text-lg font-bold font-mono">{totalErrors}</p>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Search */}
      <div className="relative max-w-xs">
        <Search className="absolute left-2.5 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
        <Input
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          placeholder="Search micro agents..."
          className="pl-8 h-8 text-xs"
        />
      </div>

      {/* Agent List */}
      <div className="space-y-3">
        {filteredAgents.map((agent) => (
          <MicroAgentCard
            key={agent.id}
            agent={agent}
            onToggle={handleToggle}
            onStart={handleStart}
            onStop={handleStop}
          />
        ))}
      </div>
    </div>
  );
}
