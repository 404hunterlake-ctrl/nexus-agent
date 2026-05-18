// ============================================================================
// Agent Card Component
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { Agent, AgentStatus } from "@/lib/nexus/types";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { Bot, Loader2, AlertTriangle, Circle, Play } from "lucide-react";
import { TrustMeter } from "./trust-meter";

interface AgentCardProps {
  agent: Agent;
  onTriggerAction?: (agentId: string) => void;
  compact?: boolean;
}

const STATUS_CONFIG: Record<AgentStatus, { icon: typeof Bot; label: string; color: string; bg: string }> = {
  idle: { icon: Circle, label: "Idle", color: "text-muted-foreground", bg: "bg-muted" },
  working: { icon: Loader2, label: "Working", color: "text-primary", bg: "bg-primary/10" },
  failed: { icon: AlertTriangle, label: "Failed", color: "text-destructive", bg: "bg-destructive/10" },
  offline: { icon: Circle, label: "Offline", color: "text-muted-foreground/50", bg: "bg-muted/50" },
};

export function AgentCard({ agent, onTriggerAction, compact }: AgentCardProps) {
  const status = STATUS_CONFIG[agent.status];
  const StatusIcon = status.icon;

  return (
    <Card className="border-border hover:border-primary/30 transition-colors">
      <CardContent className={cn("p-4", compact && "p-3")}>
        <div className="flex items-start gap-3">
          {/* Agent Avatar */}
          <div
            className={cn(
              "w-9 h-9 rounded-lg flex items-center justify-center shrink-0",
              status.bg
            )}
          >
            <Bot className={cn("h-4 w-4", status.color)} />
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-medium text-sm truncate">{agent.name}</span>
              <Badge variant="outline" className="text-[10px] h-4 px-1.5">
                {agent.type}
              </Badge>
            </div>

            <div className="flex items-center gap-2 text-xs text-muted-foreground mb-2">
              <StatusIcon
                className={cn(
                  "h-3 w-3",
                  status.color,
                  agent.status === "working" && "animate-spin"
                )}
              />
              <span>{status.label}</span>
              {agent.model && (
                <>
                  <span className="text-border">|</span>
                  <span className="font-mono">{agent.model}</span>
                </>
              )}
            </div>

            {agent.currentTask && (
              <p className="text-xs text-muted-foreground truncate mb-2">
                {agent.currentTask}
              </p>
            )}

            {!compact && (
              <div className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-muted-foreground">Trust Score</span>
                  <span className="font-mono">{(agent.trustScore * 100).toFixed(0)}%</span>
                </div>
                <TrustMeter score={agent.trustScore} size="sm" />
              </div>
            )}
          </div>

          {/* Actions */}
          {onTriggerAction && agent.status === "idle" && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 shrink-0"
                    onClick={() => onTriggerAction(agent.id)}
                  >
                    <Play className="h-3 w-3" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent>Trigger action</TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
