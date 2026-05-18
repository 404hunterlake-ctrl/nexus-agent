// ============================================================================
// Chat Message Component
// ============================================================================

"use client";

import { cn } from "@/lib/utils";
import type { ChatMessage as ChatMessageType } from "@/lib/nexus/types";
import { Bot, User, AlertCircle, FileText, Copy, Check } from "lucide-react";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useState, useCallback } from "react";

interface ChatMessageProps {
  message: ChatMessageType;
}

export function ChatMessage({ message }: ChatMessageProps) {
  const [copied, setCopied] = useState(false);

  const copyToClipboard = useCallback(() => {
    navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }, [message.content]);

  const isUser = message.role === "user";
  const isSystem = message.role === "system";

  // Simple code block detection and rendering
  const renderContent = (content: string) => {
    const parts = content.split(/(```[\s\S]*?```)/g);
    return parts.map((part, i) => {
      if (part.startsWith("```") && part.endsWith("```")) {
        const lines = part.slice(3, -3).split("\n");
        const lang = lines[0]?.trim() || "";
        const code = lang ? lines.slice(1).join("\n") : lines.join("\n");
        return (
          <div key={i} className="my-2 rounded-lg overflow-hidden border border-border">
            <div className="flex items-center justify-between px-3 py-1.5 bg-muted/50 text-xs">
              <span className="text-muted-foreground font-mono">{lang || "code"}</span>
              <Button
                variant="ghost"
                size="icon"
                className="h-5 w-5"
                onClick={() => {
                  navigator.clipboard.writeText(code);
                }}
              >
                {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
              </Button>
            </div>
            <pre className="p-3 overflow-x-auto text-xs leading-relaxed font-mono bg-background/50">
              <code>{code}</code>
            </pre>
          </div>
        );
      }

      // Handle inline code
      const inlineParts = part.split(/(`[^`]+`)/g);
      return (
        <span key={i}>
          {inlineParts.map((inline, j) => {
            if (inline.startsWith("`") && inline.endsWith("`")) {
              return (
                <code
                  key={j}
                  className="px-1.5 py-0.5 rounded bg-muted text-primary font-mono text-xs"
                >
                  {inline.slice(1, -1)}
                </code>
              );
            }
            return <span key={j}>{inline}</span>;
          })}
        </span>
      );
    });
  };

  return (
    <div
      className={cn(
        "flex gap-3 px-4 py-3",
        isUser ? "flex-row-reverse" : "",
        isSystem && "bg-muted/30"
      )}
    >
      <Avatar className="h-7 w-7 shrink-0 mt-0.5">
        <AvatarFallback
          className={cn(
            "text-xs",
            isUser
              ? "bg-primary/20 text-primary"
              : isSystem
              ? "bg-warning/20 text-warning"
              : "bg-primary/20 text-primary"
          )}
        >
          {isUser ? <User className="h-3.5 w-3.5" /> : isSystem ? <AlertCircle className="h-3.5 w-3.5" /> : <Bot className="h-3.5 w-3.5" />}
        </AvatarFallback>
      </Avatar>

      <div className={cn("flex-1 min-w-0", isUser && "flex flex-col items-end")}>
        {/* Header */}
        <div className={cn("flex items-center gap-2 mb-1", isUser && "flex-row-reverse")}>
          <span className="text-xs font-medium">
            {isUser ? "You" : isSystem ? "System" : message.agentName || "NEXUS"}
          </span>
          {message.agentName && !isUser && !isSystem && (
            <Badge variant="outline" className="text-[10px] h-4 px-1.5">
              {message.agentName}
            </Badge>
          )}
          {message.model && (
            <Badge variant="secondary" className="text-[10px] h-4 px-1.5 font-mono">
              {message.model}
            </Badge>
          )}
          <span className="text-[10px] text-muted-foreground">
            {new Date(message.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
          </span>
        </div>

        {/* Content */}
        <div
          className={cn(
            "rounded-xl px-3 py-2 text-sm leading-relaxed max-w-[85%]",
            isUser
              ? "bg-primary text-primary-foreground"
              : isSystem
              ? "bg-muted text-foreground"
              : "bg-card border border-border text-foreground"
          )}
        >
          {renderContent(message.content)}
          {message.isStreaming && (
            <span className="inline-block w-1.5 h-4 bg-primary/60 animate-nexus-pulse ml-0.5 align-text-bottom" />
          )}
        </div>

        {/* Attachments */}
        {message.attachments && message.attachments.length > 0 && (
          <div className="flex gap-2 mt-2 flex-wrap">
            {message.attachments.map((att) => (
              <div
                key={att.id}
                className="flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50 text-xs"
              >
                <FileText className="h-3 w-3 text-muted-foreground" />
                <span className="text-muted-foreground">{att.name}</span>
              </div>
            ))}
          </div>
        )}

        {/* Actions */}
        {!isUser && !isSystem && !message.isStreaming && (
          <div className="flex gap-1 mt-1">
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6"
              onClick={copyToClipboard}
            >
              {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
            </Button>
          </div>
        )}
      </div>
    </div>
  );
}
