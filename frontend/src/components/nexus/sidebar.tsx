// ============================================================================
// NEXUS Sidebar Navigation
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { NavPage } from "@/lib/nexus/types";
import {
  LayoutDashboard,
  MessageSquare,
  HardDrive,
  Shield,
  Cpu,
  Bot,
  Zap,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useState } from "react";

interface SidebarProps {
  activePage: NavPage;
  onNavigate: (page: NavPage) => void;
  wsConnected: boolean;
}

const NAV_ITEMS: { page: NavPage; label: string; icon: React.ElementType }[] = [
  { page: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { page: "chat", label: "Chat", icon: MessageSquare },
  { page: "agents", label: "Agents", icon: Bot },
  { page: "models", label: "Models", icon: Cpu },
  { page: "storage", label: "Storage", icon: HardDrive },
  { page: "vault", label: "Vault", icon: Shield },
  { page: "micro", label: "Micro Agents", icon: Zap },
];

export function NexusSidebar({ activePage, onNavigate, wsConnected }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false);

  return (
    <TooltipProvider delayDuration={0}>
      <aside
        className={cn(
          "flex flex-col h-screen bg-card border-r border-border transition-all duration-300 shrink-0",
          collapsed ? "w-16" : "w-56"
        )}
      >
        {/* Logo */}
        <div className="flex items-center gap-2 px-4 h-14 border-b border-border">
          <div className="w-8 h-8 rounded-lg bg-primary flex items-center justify-center shrink-0">
            <Zap className="w-4 h-4 text-primary-foreground" />
          </div>
          {!collapsed && (
            <div className="flex flex-col">
              <span className="font-bold text-sm tracking-wider gradient-text">NEXUS</span>
              <span className="text-[10px] text-muted-foreground">Multi-AI Platform</span>
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 py-4 px-2 space-y-1 custom-scrollbar overflow-y-auto">
          {NAV_ITEMS.map(({ page, label, icon: Icon }) => {
            const isActive = activePage === page;
            const button = (
              <Button
                key={page}
                variant={isActive ? "secondary" : "ghost"}
                size={collapsed ? "icon" : "default"}
                className={cn(
                  "w-full justify-start gap-3 transition-colors",
                  isActive && "bg-primary/10 text-primary hover:bg-primary/15",
                  collapsed && "justify-center px-0"
                )}
                onClick={() => onNavigate(page)}
              >
                <Icon className={cn("w-4 h-4 shrink-0", isActive && "text-primary")} />
                {!collapsed && <span className="text-sm">{label}</span>}
              </Button>
            );

            if (collapsed) {
              return (
                <Tooltip key={page}>
                  <TooltipTrigger asChild>{button}</TooltipTrigger>
                  <TooltipContent side="right" sideOffset={8}>
                    {label}
                  </TooltipContent>
                </Tooltip>
              );
            }
            return button;
          })}
        </nav>

        {/* Footer */}
        <div className="px-2 py-3 border-t border-border space-y-2">
          {/* Connection Status */}
          {!collapsed && (
            <div className="flex items-center gap-2 px-3 text-xs">
              <div
                className={cn(
                  "w-2 h-2 rounded-full",
                  wsConnected ? "bg-success animate-nexus-pulse" : "bg-destructive"
                )}
              />
              <span className="text-muted-foreground">
                {wsConnected ? "Connected" : "Disconnected"}
              </span>
            </div>
          )}

          {/* Collapse Toggle */}
          <Button
            variant="ghost"
            size="sm"
            className="w-full justify-center"
            onClick={() => setCollapsed(!collapsed)}
          >
            {collapsed ? (
              <ChevronRight className="w-4 h-4" />
            ) : (
              <ChevronLeft className="w-4 h-4" />
            )}
          </Button>
        </div>
      </aside>
    </TooltipProvider>
  );
}
