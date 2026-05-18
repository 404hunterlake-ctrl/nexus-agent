// ============================================================================
// Trust Meter Component — Visual trust score indicator
// ============================================================================

"use client";

import { cn } from "@/lib/utils";

interface TrustMeterProps {
  score: number; // 0-1
  size?: "sm" | "md" | "lg";
  showLabel?: boolean;
  breakdown?: Record<string, number>;
}

export function TrustMeter({ score, size = "md", showLabel = false, breakdown }: TrustMeterProps) {
  const percentage = Math.round(score * 100);
  const level = percentage >= 80 ? "high" : percentage >= 50 ? "medium" : "low";

  const sizeConfig = {
    sm: { bar: "h-1.5", text: "text-[10px]", wrapper: "w-full" },
    md: { bar: "h-2.5", text: "text-xs", wrapper: "w-full" },
    lg: { bar: "h-4", text: "text-sm", wrapper: "w-48" },
  };

  const config = sizeConfig[size];

  return (
    <div className={config.wrapper}>
      <div className={cn("w-full rounded-full bg-muted overflow-hidden", config.bar)}>
        <div
          className={cn(
            "h-full rounded-full transition-all duration-500",
            config.bar,
            level === "high" && "trust-gradient-high",
            level === "medium" && "trust-gradient-medium",
            level === "low" && "trust-gradient-low"
          )}
          style={{ width: `${percentage}%` }}
        />
      </div>

      {showLabel && (
        <div className={cn("mt-1 text-center", config.text, "text-muted-foreground")}>
          {percentage}%
        </div>
      )}

      {breakdown && size !== "sm" && (
        <div className="mt-2 grid grid-cols-2 gap-1">
          {Object.entries(breakdown).map(([key, value]) => (
            <div key={key} className="flex items-center gap-1.5">
              <div
                className={cn(
                  "h-1 rounded-full",
                  value >= 0.8
                    ? "bg-success"
                    : value >= 0.5
                    ? "bg-warning"
                    : "bg-destructive"
                )}
                style={{ width: `${Math.round(value * 100)}%`, maxWidth: "40px" }}
              />
              <span className="text-[10px] text-muted-foreground capitalize truncate">
                {key.replace(/([A-Z])/g, " $1").trim()}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
