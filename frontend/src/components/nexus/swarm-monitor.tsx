// ============================================================================
// Swarm Monitor Component — Live swarm visualization
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { Swarm } from "@/lib/nexus/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { Activity, CheckCircle, XCircle, Loader2 } from "lucide-react";

interface SwarmMonitorProps {
  swarms: Swarm[];
}

export function SwarmMonitor({ swarms }: SwarmMonitorProps) {
  return (
    <Card className="border-border">
      <CardHeader className="pb-3">
        <CardTitle className="flex items-center gap-2 text-sm">
          <Activity className="h-4 w-4 text-primary" />
          Active Swarms
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {swarms.length === 0 ? (
          <p className="text-xs text-muted-foreground text-center py-4">
            No active swarms
          </p>
        ) : (
          swarms.map((swarm) => (
            <div
              key={swarm.id}
              className="p-3 rounded-lg border border-border bg-background/50 space-y-2"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium">{swarm.name}</span>
                  <SwarmStatusBadge status={swarm.status} />
                </div>
                <span className="text-xs text-muted-foreground">
                  {swarm.agents.length} agent{swarm.agents.length !== 1 ? "s" : ""}
                </span>
              </div>

              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">Progress</span>
                  <span className="font-mono">
                    {swarm.completedTasks}/{swarm.taskCount}
                  </span>
                </div>
                <Progress
                  value={(swarm.completedTasks / swarm.taskCount) * 100}
                  className="h-1.5"
                />
              </div>

              {/* Agent nodes visualization */}
              <div className="flex gap-1 flex-wrap">
                {swarm.agents.map((agentId, i) => (
                  <div
                    key={i}
                    className="w-6 h-6 rounded-full border border-border bg-muted/50 flex items-center justify-center"
                    title={agentId}
                  >
                    <div
                      className={cn(
                        "w-2 h-2 rounded-full",
                        swarm.status === "active"
                          ? "bg-success animate-nexus-pulse"
                          : swarm.status === "completed"
                          ? "bg-primary"
                          : swarm.status === "failed"
                          ? "bg-destructive"
                          : "bg-muted-foreground"
                      )}
                    />
                  </div>
                ))}
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}

function SwarmStatusBadge({ status }: { status: Swarm["status"] }) {
  const config = {
    active: { icon: Loader2, label: "Active", className: "bg-success/10 text-success", animate: true },
    idle: { icon: Activity, label: "Idle", className: "bg-muted text-muted-foreground", animate: false },
    completed: { icon: CheckCircle, label: "Done", className: "bg-primary/10 text-primary", animate: false },
    failed: { icon: XCircle, label: "Failed", className: "bg-destructive/10 text-destructive", animate: false },
  };
  const c = config[status];
  const Icon = c.icon;

  return (
    <Badge variant="outline" className={cn("text-[10px] h-5 gap-1", c.className)}>
      <Icon className={cn("h-2.5 w-2.5", c.animate && "animate-spin")} />
      {c.label}
    </Badge>
  );
}
