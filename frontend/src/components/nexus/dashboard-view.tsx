// ============================================================================
// Dashboard View — System overview, swarm monitor, agent status, model status
// ============================================================================

"use client";

import { useState, useMemo } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SwarmMonitor } from "@/components/nexus/swarm-monitor";
import { AgentCard } from "@/components/nexus/agent-card";
import { ModelStatus } from "@/components/nexus/model-status";
import { TrustMeter } from "@/components/nexus/trust-meter";
import type { Agent, AIModel, Swarm, SystemStats, TaskHistory, CostEntry } from "@/lib/nexus/types";
import {
  Bot,
  CheckCircle,
  XCircle,
  Loader2,
  Cpu,
  HardDrive,
  DollarSign,
  Activity,
  TrendingUp,
  MemoryStick,
} from "lucide-react";
import { AreaChart, Area, XAxis, YAxis, Tooltip as RechartsTooltip, ResponsiveContainer, BarChart, Bar } from "recharts";

// ---- Mock Data ----
const MOCK_STATS: SystemStats = {
  totalAgents: 6,
  activeAgents: 2,
  totalTasks: 147,
  completedTasks: 132,
  failedTasks: 5,
  memoryUsage: { shortTerm: 128, working: 256, longTerm: 1024, total: 1408, limit: 4096 },
  uptime: 345600, // 4 days
};

const MOCK_SWARMS: Swarm[] = [
  { id: "swarm-1", name: "Market Analysis Swarm", status: "active", taskCount: 8, completedTasks: 3, agents: ["agent-1", "agent-3", "agent-5"], createdAt: new Date(Date.now() - 3600000).toISOString() },
  { id: "swarm-2", name: "Code Review Pipeline", status: "idle", taskCount: 4, completedTasks: 4, agents: ["agent-6", "agent-2"], createdAt: new Date(Date.now() - 7200000).toISOString() },
  { id: "swarm-3", name: "Documentation Generator", status: "completed", taskCount: 12, completedTasks: 12, agents: ["agent-4", "agent-1"], createdAt: new Date(Date.now() - 86400000).toISOString() },
];

const MOCK_TASK_HISTORY: TaskHistory[] = [
  { id: "t1", type: "code_generation", agent: "CodeForge", model: "claude-3.5-sonnet", status: "completed", duration: 12.4, cost: 0.023, timestamp: new Date(Date.now() - 600000).toISOString() },
  { id: "t2", type: "research", agent: "DeepSearch", model: "gemini-2.0-flash", status: "running", duration: 45.2, cost: 0.001, timestamp: new Date(Date.now() - 1200000).toISOString() },
  { id: "t3", type: "code_review", agent: "Sentinel", model: "claude-3.5-sonnet", status: "completed", duration: 8.1, cost: 0.015, timestamp: new Date(Date.now() - 1800000).toISOString() },
  { id: "t4", type: "data_analysis", agent: "DataLens", model: "llama-3.3-70b", status: "failed", duration: 3.2, cost: 0.0, timestamp: new Date(Date.now() - 2400000).toISOString() },
  { id: "t5", type: "writing", agent: "Scribe", model: "gpt-4o-mini", status: "completed", duration: 5.7, cost: 0.002, timestamp: new Date(Date.now() - 3000000).toISOString() },
  { id: "t6", type: "code_generation", agent: "CodeForge", model: "gpt-4o", status: "completed", duration: 15.3, cost: 0.045, timestamp: new Date(Date.now() - 3600000).toISOString() },
  { id: "t7", type: "orchestration", agent: "Orchestrator", model: "gpt-4o", status: "completed", duration: 22.8, cost: 0.068, timestamp: new Date(Date.now() - 4200000).toISOString() },
  { id: "t8", type: "research", agent: "DeepSearch", model: "gemini-2.0-flash", status: "completed", duration: 18.5, cost: 0.001, timestamp: new Date(Date.now() - 4800000).toISOString() },
];

const MOCK_COST_DATA: CostEntry[] = Array.from({ length: 7 }, (_, i) => ({
  model: "GPT-4o",
  tokens: Math.floor(Math.random() * 200000) + 100000,
  cost: Math.random() * 0.5 + 0.1,
  date: new Date(Date.now() - (6 - i) * 86400000).toISOString().split("T")[0],
})).concat(
  Array.from({ length: 7 }, (_, i) => ({
    model: "Claude 3.5",
    tokens: Math.floor(Math.random() * 150000) + 80000,
    cost: Math.random() * 0.3 + 0.05,
    date: new Date(Date.now() - (6 - i) * 86400000).toISOString().split("T")[0],
  }))
);

interface DashboardViewProps {
  agents: Agent[];
  models: AIModel[];
}

export function DashboardView({ agents, models }: DashboardViewProps) {
  const stats = MOCK_STATS;
  const activeAgents = agents.filter((a) => a.status === "working");
  const idleAgents = agents.filter((a) => a.status === "idle");
  const failedAgents = agents.filter((a) => a.status === "failed");

  // Process cost data for chart
  const costByDate = useMemo(() => {
    const map = new Map<string, { date: string; gpt4o: number; claude: number; other: number }>();
    const last7Days = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(Date.now() - (6 - i) * 86400000);
      return d.toISOString().split("T")[0];
    });

    last7Days.forEach((date) => {
      map.set(date, { date: date.slice(5), gpt4o: 0, claude: 0, other: 0 });
    });

    MOCK_COST_DATA.forEach((entry) => {
      const existing = map.get(entry.date);
      if (existing) {
        if (entry.model === "GPT-4o") existing.gpt4o += entry.cost;
        else if (entry.model === "Claude 3.5") existing.claude += entry.cost;
        else existing.other += entry.cost;
      }
    });

    return Array.from(map.values());
  }, []);

  // Task type distribution for chart
  const taskDistribution = useMemo(() => {
    const counts: Record<string, number> = {};
    MOCK_TASK_HISTORY.forEach((t) => {
      counts[t.type] = (counts[t.type] || 0) + 1;
    });
    return Object.entries(counts).map(([type, count]) => ({
      type: type.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
      count,
    }));
  }, []);

  const formatUptime = (seconds: number) => {
    const days = Math.floor(seconds / 86400);
    const hours = Math.floor((seconds % 86400) / 3600);
    return `${days}d ${hours}h`;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold">Dashboard</h1>
        <p className="text-sm text-muted-foreground mt-1">
          System overview and real-time monitoring
        </p>
      </div>

      {/* Stat Cards Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard
          icon={Bot}
          label="Active Agents"
          value={`${stats.activeAgents}/${stats.totalAgents}`}
          color="text-primary"
        />
        <StatCard
          icon={CheckCircle}
          label="Completed Tasks"
          value={`${stats.completedTasks}`}
          subtitle={`${stats.failedTasks} failed`}
          color="text-success"
        />
        <StatCard
          icon={MemoryStick}
          label="Memory Usage"
          value={`${(stats.memoryUsage.total / 1024).toFixed(1)}MB`}
          subtitle={`${((stats.memoryUsage.total / stats.memoryUsage.limit) * 100).toFixed(0)}% of limit`}
          color="text-warning"
        />
        <StatCard
          icon={Activity}
          label="Uptime"
          value={formatUptime(stats.uptime)}
          subtitle="Since last restart"
          color="text-success"
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Swarm Monitor + Task History */}
        <div className="lg:col-span-2 space-y-6">
          {/* Swarm Monitor */}
          <SwarmMonitor swarms={MOCK_SWARMS} />

          {/* Cost Chart */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <DollarSign className="h-4 w-4 text-primary" />
                Cost Tracker (7 days)
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={costByDate}>
                    <defs>
                      <linearGradient id="colorGpt" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0} />
                      </linearGradient>
                      <linearGradient id="colorClaude" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#22c55e" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#22c55e" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} stroke="#888" />
                    <YAxis tick={{ fontSize: 10 }} stroke="#888" />
                    <RechartsTooltip
                      contentStyle={{
                        backgroundColor: "oklch(0.16 0.006 280)",
                        border: "1px solid oklch(1 0 0 / 8%)",
                        borderRadius: "8px",
                        fontSize: "12px",
                      }}
                    />
                    <Area type="monotone" dataKey="gpt4o" stroke="#8b5cf6" fill="url(#colorGpt)" name="GPT-4o" />
                    <Area type="monotone" dataKey="claude" stroke="#22c55e" fill="url(#colorClaude)" name="Claude" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>

              {/* Cost per model */}
              <div className="flex gap-4 mt-3">
                {models.slice(0, 4).map((m) => (
                  <div key={m.id} className="text-xs">
                    <span className="text-muted-foreground">{m.name}</span>
                    <div className="font-mono">${(m.totalUsage * m.costPerToken).toFixed(2)}</div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* Task Distribution */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <TrendingUp className="h-4 w-4 text-primary" />
                Task Distribution
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-36">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={taskDistribution}>
                    <XAxis dataKey="type" tick={{ fontSize: 10 }} stroke="#888" />
                    <YAxis tick={{ fontSize: 10 }} stroke="#888" />
                    <RechartsTooltip
                      contentStyle={{
                        backgroundColor: "oklch(0.16 0.006 280)",
                        border: "1px solid oklch(1 0 0 / 8%)",
                        borderRadius: "8px",
                        fontSize: "12px",
                      }}
                    />
                    <Bar dataKey="count" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          {/* Agent Status Grid */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Bot className="h-4 w-4 text-primary" />
                Agent Status
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {agents.map((agent) => (
                <AgentCard key={agent.id} agent={agent} compact />
              ))}
            </CardContent>
          </Card>

          {/* Model Availability */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Cpu className="h-4 w-4 text-primary" />
                Model Status
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {models.map((model) => (
                <ModelStatus key={model.id} model={model} compact />
              ))}
            </CardContent>
          </Card>

          {/* Memory Stats */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <HardDrive className="h-4 w-4 text-primary" />
                Memory
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {[
                { label: "Short-Term", value: stats.memoryUsage.shortTerm, total: stats.memoryUsage.limit, color: "bg-primary" },
                { label: "Working", value: stats.memoryUsage.working, total: stats.memoryUsage.limit, color: "bg-warning" },
                { label: "Long-Term", value: stats.memoryUsage.longTerm, total: stats.memoryUsage.limit, color: "bg-success" },
              ].map((mem) => (
                <div key={mem.label}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-muted-foreground">{mem.label}</span>
                    <span className="font-mono">{mem.value}MB</span>
                  </div>
                  <Progress value={(mem.value / mem.total) * 100} className="h-1.5" />
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Trust Score Overview */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">Trust Overview</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {agents.slice(0, 4).map((agent) => (
                <div key={agent.id}>
                  <div className="flex items-center justify-between text-xs mb-1">
                    <span className="text-muted-foreground">{agent.name}</span>
                    <span className="font-mono">{(agent.trustScore * 100).toFixed(0)}%</span>
                  </div>
                  <TrustMeter score={agent.trustScore} size="sm" />
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Recent Tasks */}
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="text-sm">Recent Tasks</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 max-h-64 overflow-y-auto custom-scrollbar">
              {MOCK_TASK_HISTORY.slice(0, 6).map((task) => (
                <div key={task.id} className="flex items-center gap-2 text-xs">
                  {task.status === "completed" && <CheckCircle className="h-3 w-3 text-success shrink-0" />}
                  {task.status === "failed" && <XCircle className="h-3 w-3 text-destructive shrink-0" />}
                  {task.status === "running" && <Loader2 className="h-3 w-3 text-primary animate-spin shrink-0" />}
                  <div className="flex-1 min-w-0">
                    <span className="truncate">{task.type.replace(/_/g, " ")}</span>
                    <span className="text-muted-foreground"> by {task.agent}</span>
                  </div>
                  <span className="text-muted-foreground font-mono shrink-0">${task.cost.toFixed(3)}</span>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}

function StatCard({
  icon: Icon,
  label,
  value,
  subtitle,
  color,
}: {
  icon: typeof Bot;
  label: string;
  value: string;
  subtitle?: string;
  color: string;
}) {
  return (
    <Card className="border-border">
      <CardContent className="p-4">
        <div className="flex items-center gap-3">
          <div className={`w-9 h-9 rounded-lg bg-muted/50 flex items-center justify-center shrink-0`}>
            <Icon className={`h-4 w-4 ${color}`} />
          </div>
          <div>
            <p className="text-xs text-muted-foreground">{label}</p>
            <p className="text-lg font-bold font-mono">{value}</p>
            {subtitle && <p className="text-[10px] text-muted-foreground">{subtitle}</p>}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
