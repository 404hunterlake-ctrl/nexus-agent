// ============================================================================
// Model Status Component — Model availability indicator
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { AIModel, ModelStatus } from "@/lib/nexus/types";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { CheckCircle, XCircle, Clock, Zap, AlertTriangle } from "lucide-react";

interface ModelStatusProps {
  model: AIModel;
  compact?: boolean;
}

const STATUS_ICONS: Record<ModelStatus, { icon: typeof CheckCircle; color: string; label: string }> = {
  available: { icon: CheckCircle, color: "text-success", label: "Available" },
  rate_limited: { icon: Clock, color: "text-warning", label: "Rate Limited" },
  offline: { icon: XCircle, color: "text-destructive", label: "Offline" },
  busy: { icon: Zap, color: "text-primary", label: "Busy" },
};

export function ModelStatus({ model, compact }: ModelStatusProps) {
  const statusConfig = STATUS_ICONS[model.status];
  const StatusIcon = statusConfig.icon;

  if (compact) {
    return (
      <TooltipProvider>
        <Tooltip>
          <TooltipTrigger asChild>
            <div className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50">
              <StatusIcon className={cn("h-3 w-3", statusConfig.color)} />
              <span className="text-xs font-medium truncate">{model.name}</span>
            </div>
          </TooltipTrigger>
          <TooltipContent>
            <div className="text-xs space-y-1">
              <div>{model.provider} — {statusConfig.label}</div>
              {model.freeTierWindow && (
                <div>
                  Free tier: {model.freeTierWindow.usedRequests}/{model.freeTierWindow.maxRequests} used
                </div>
              )}
            </div>
          </TooltipContent>
        </Tooltip>
      </TooltipProvider>
    );
  }

  return (
    <div className="p-3 rounded-lg border border-border bg-card space-y-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <StatusIcon className={cn("h-4 w-4", statusConfig.color)} />
          <span className="font-medium text-sm">{model.name}</span>
        </div>
        <Badge
          variant="outline"
          className={cn(
            "text-[10px] h-5",
            model.status === "available" && "border-success/30 text-success",
            model.status === "rate_limited" && "border-warning/30 text-warning",
            model.status === "offline" && "border-destructive/30 text-destructive",
            model.status === "busy" && "border-primary/30 text-primary"
          )}
        >
          {statusConfig.label}
        </Badge>
      </div>

      {/* Provider */}
      <div className="text-xs text-muted-foreground">{model.provider}</div>

      {/* Free Tier Window */}
      {model.freeTierWindow && (
        <div className="space-y-1.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-muted-foreground">Free Tier</span>
            <span className="font-mono">
              {model.freeTierWindow.usedRequests}/{model.freeTierWindow.maxRequests}
            </span>
          </div>
          <Progress
            value={(model.freeTierWindow.usedRequests / model.freeTierWindow.maxRequests) * 100}
            className="h-1.5"
          />
          <div className="text-[10px] text-muted-foreground">
            Window: {model.freeTierWindow.startHour}:00 — {model.freeTierWindow.endHour}:00 UTC
          </div>
        </div>
      )}

      {/* Rate Limits */}
      <div className="grid grid-cols-2 gap-2">
        <div className="text-xs">
          <span className="text-muted-foreground">RPM</span>
          <div className="font-mono">
            {model.rateLimit.currentRpm}/{model.rateLimit.requestsPerMinute}
          </div>
        </div>
        <div className="text-xs">
          <span className="text-muted-foreground">TPM</span>
          <div className="font-mono">
            {(model.rateLimit.currentTpm / 1000).toFixed(0)}k/{(model.rateLimit.tokensPerMinute / 1000).toFixed(0)}k
          </div>
        </div>
      </div>

      {/* Capabilities */}
      <div className="flex gap-1 flex-wrap">
        {model.capabilities.map((cap) => (
          <Badge key={cap} variant="secondary" className="text-[10px] h-4 px-1.5">
            {cap}
          </Badge>
        ))}
      </div>
    </div>
  );
}
