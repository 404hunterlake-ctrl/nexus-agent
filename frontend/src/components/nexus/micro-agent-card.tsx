// ============================================================================
// Micro Agent Card Component
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { MicroAgent, MicroAgentStatus } from "@/lib/nexus/types";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  Zap,
  Play,
  Square,
  Clock,
  AlertTriangle,
  Loader2,
  Calendar,
} from "lucide-react";

interface MicroAgentCardProps {
  agent: MicroAgent;
  onToggle: (agentId: string, enabled: boolean) => void;
  onStart: (agentId: string) => void;
  onStop: (agentId: string) => void;
}

const STATUS_CONFIG: Record<MicroAgentStatus, { icon: typeof Zap; color: string; label: string }> = {
  running: { icon: Loader2, color: "text-success", label: "Running" },
  stopped: { icon: Square, color: "text-muted-foreground", label: "Stopped" },
  error: { icon: AlertTriangle, color: "text-destructive", label: "Error" },
};

function formatNextRun(dateStr?: string) {
  if (!dateStr) return "—";
  const d = new Date(dateStr);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function MicroAgentCard({ agent, onToggle, onStart, onStop }: MicroAgentCardProps) {
  const status = STATUS_CONFIG[agent.status];
  const StatusIcon = status.icon;

  return (
    <Card className={cn("border-border", !agent.enabled && "opacity-60")}>
      <CardContent className="p-4">
        <div className="flex items-start gap-3">
          {/* Icon */}
          <div
            className={cn(
              "w-9 h-9 rounded-lg flex items-center justify-center shrink-0",
              agent.status === "running" && "bg-success/10",
              agent.status === "stopped" && "bg-muted",
              agent.status === "error" && "bg-destructive/10"
            )}
          >
            <StatusIcon
              className={cn(
                "h-4 w-4",
                status.color,
                agent.status === "running" && "animate-spin"
              )}
            />
          </div>

          {/* Info */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1">
              <span className="font-medium text-sm truncate">{agent.name}</span>
              <Badge
                variant="outline"
                className={cn(
                  "text-[10px] h-4 px-1.5",
                  agent.status === "running" && "border-success/30 text-success",
                  agent.status === "stopped" && "text-muted-foreground",
                  agent.status === "error" && "border-destructive/30 text-destructive"
                )}
              >
                {status.label}
              </Badge>
            </div>

            <p className="text-xs text-muted-foreground mb-2 line-clamp-2">
              {agent.description}
            </p>

            <div className="grid grid-cols-3 gap-3 text-xs">
              <div>
                <span className="text-muted-foreground">Schedule</span>
                <div className="flex items-center gap-1 font-mono">
                  <Calendar className="h-3 w-3 text-muted-foreground" />
                  {agent.schedule}
                </div>
              </div>
              <div>
                <span className="text-muted-foreground">Runs</span>
                <div className="font-mono">{agent.runCount}</div>
              </div>
              <div>
                <span className="text-muted-foreground">Errors</span>
                <div
                  className={cn(
                    "font-mono",
                    agent.errorCount > 0 ? "text-destructive" : "text-muted-foreground"
                  )}
                >
                  {agent.errorCount}
                </div>
              </div>
            </div>

            {agent.lastError && (
              <div className="mt-2 text-xs text-destructive bg-destructive/5 px-2 py-1 rounded">
                {agent.lastError}
              </div>
            )}

            <div className="flex items-center gap-1 mt-2 text-[10px] text-muted-foreground">
              <Clock className="h-3 w-3" />
              {agent.lastRun
                ? `Last: ${new Date(agent.lastRun).toLocaleString()}`
                : "Never run"}
              {agent.nextRun && ` • Next: ${formatNextRun(agent.nextRun)}`}
            </div>
          </div>

          {/* Controls */}
          <div className="flex flex-col items-end gap-2 shrink-0">
            <div className="flex items-center gap-2">
              <span className="text-xs text-muted-foreground">Enabled</span>
              <Switch
                checked={agent.enabled}
                onCheckedChange={(checked) => onToggle(agent.id, checked)}
              />
            </div>
            <div className="flex gap-1">
              {agent.status === "running" ? (
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        variant="outline"
                        size="icon"
                        className="h-7 w-7"
                        onClick={() => onStop(agent.id)}
                      >
                        <Square className="h-3 w-3" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>Stop</TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              ) : (
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        variant="outline"
                        size="icon"
                        className="h-7 w-7"
                        onClick={() => onStart(agent.id)}
                        disabled={!agent.enabled}
                      >
                        <Play className="h-3 w-3" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>Start</TooltipContent>
                  </Tooltip>
                </TooltipProvider>
              )}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
