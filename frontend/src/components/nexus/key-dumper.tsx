// ============================================================================
// Key Dumper Component — API key paste-and-detect
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import { cn } from "@/lib/utils";
import type { APIKey, KeyDetection } from "@/lib/nexus/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import {
  Search,
  Shield,
  ShieldCheck,
  ShieldAlert,
  Trash2,
  Key,
  Eye,
  EyeOff,
  Loader2,
  CheckCircle,
  XCircle,
} from "lucide-react";

interface KeyDumperProps {
  storedKeys: APIKey[];
  onDetect: (text: string) => Promise<KeyDetection[]>;
  onStore: (detections: KeyDetection[], rawText: string) => Promise<void>;
  onVerify: (keyId: string) => Promise<boolean>;
  onDelete: (keyId: string) => void;
}

// Built-in key pattern detection
const KEY_PATTERNS: { name: string; pattern: RegExp; confidence: number }[] = [
  { name: "OpenAI", pattern: /sk-[a-zA-Z0-9]{32,}/, confidence: 0.95 },
  { name: "Anthropic", pattern: /sk-ant-[a-zA-Z0-9-]{32,}/, confidence: 0.95 },
  { name: "Google AI", pattern: /AIza[a-zA-Z0-9_-]{35}/, confidence: 0.93 },
  { name: "Groq", pattern: /gsk_[a-zA-Z0-9]{32,}/, confidence: 0.92 },
  { name: "DeepSeek", pattern: /sk-[a-f0-9]{32,}/, confidence: 0.80 },
  { name: "Mistral", pattern: /[a-zA-Z0-9]{32,}/, confidence: 0.40 },
  { name: "HuggingFace", pattern: /hf_[a-zA-Z0-9]{34}/, confidence: 0.93 },
  { name: "AWS", pattern: /AKIA[A-Z0-9]{16}/, confidence: 0.95 },
  { name: "GitHub", pattern: /ghp_[a-zA-Z0-9]{36}/, confidence: 0.95 },
  { name: "Stripe", pattern: /sk_live_[a-zA-Z0-9]{24,}/, confidence: 0.95 },
];

export function KeyDumper({ storedKeys, onDetect, onStore, onVerify, onDelete }: KeyDumperProps) {
  const [rawText, setRawText] = useState("");
  const [detections, setDetections] = useState<KeyDetection[]>([]);
  const [isDetecting, setIsDetecting] = useState(false);
  const [isStoring, setIsStoring] = useState(false);
  const [verifying, setVerifying] = useState<string | null>(null);
  const [showKeys, setShowKeys] = useState<Record<string, boolean>>({});

  const handleDetect = useCallback(async () => {
    if (!rawText.trim()) return;
    setIsDetecting(true);
    try {
      // Client-side detection as fallback
      const clientDetections: KeyDetection[] = [];
      KEY_PATTERNS.forEach(({ name, pattern, confidence }) => {
        const match = rawText.match(pattern);
        if (match) {
          clientDetections.push({
            service: name,
            confidence,
            keyPreview: `${match[0].slice(0, 8)}...${match[0].slice(-4)}`,
            startIndex: match.index || 0,
            endIndex: (match.index || 0) + match[0].length,
          });
        }
      });

      // Try server detection, fallback to client
      try {
        const serverDetections = await onDetect(rawText);
        setDetections(serverDetections.length > 0 ? serverDetections : clientDetections);
      } catch {
        setDetections(clientDetections);
      }
    } finally {
      setIsDetecting(false);
    }
  }, [rawText, onDetect]);

  const handleStore = useCallback(async () => {
    if (detections.length === 0) return;
    setIsStoring(true);
    try {
      await onStore(detections, rawText);
      setDetections([]);
      setRawText("");
    } finally {
      setIsStoring(false);
    }
  }, [detections, rawText, onStore]);

  const handleVerify = useCallback(
    async (keyId: string) => {
      setVerifying(keyId);
      try {
        await onVerify(keyId);
      } finally {
        setVerifying(null);
      }
    },
    [onVerify]
  );

  const toggleKeyVisibility = useCallback((keyId: string) => {
    setShowKeys((prev) => ({ ...prev, [keyId]: !prev[keyId] }));
  }, []);

  return (
    <div className="space-y-6">
      {/* Paste Area */}
      <Card className="border-border">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-sm">
            <Key className="h-4 w-4 text-primary" />
            API Key Dumper
          </CardTitle>
          <p className="text-xs text-muted-foreground">
            Paste all your API keys here. We&apos;ll auto-detect the service and store them securely.
          </p>
        </CardHeader>
        <CardContent className="space-y-3">
          <Textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            placeholder="Paste your API keys, environment variables, config files...&#10;&#10;Example:&#10;OPENAI_API_KEY=sk-abc123...&#10;ANTHROPIC_API_KEY=sk-ant-xyz789...&#10;GOOGLE_AI_KEY=AIza..."
            className="min-h-[160px] font-mono text-xs"
          />
          <div className="flex items-center gap-2">
            <Button
              onClick={handleDetect}
              disabled={!rawText.trim() || isDetecting}
              size="sm"
              className="gap-2"
            >
              {isDetecting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Search className="h-3.5 w-3.5" />
              )}
              Auto-Detect
            </Button>
            {detections.length > 0 && (
              <Button
                onClick={handleStore}
                disabled={isStoring}
                variant="outline"
                size="sm"
                className="gap-2"
              >
                {isStoring ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <ShieldCheck className="h-3.5 w-3.5" />
                )}
                Confirm & Store ({detections.length})
              </Button>
            )}
            {rawText && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setRawText("");
                  setDetections([]);
                }}
              >
                Clear
              </Button>
            )}
          </div>
        </CardContent>
      </Card>

      {/* Detections */}
      {detections.length > 0 && (
        <Card className="border-border">
          <CardHeader className="pb-3">
            <CardTitle className="text-sm">Detected Keys</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-2">
              {detections.map((det, i) => (
                <div
                  key={i}
                  className="flex items-center justify-between p-3 rounded-lg border border-border bg-background/50"
                >
                  <div className="flex items-center gap-3">
                    <Shield
                      className={cn(
                        "h-4 w-4",
                        det.confidence >= 0.9
                          ? "text-success"
                          : det.confidence >= 0.7
                          ? "text-warning"
                          : "text-destructive"
                      )}
                    />
                    <div>
                      <span className="text-sm font-medium">{det.service}</span>
                      <div className="text-xs text-muted-foreground font-mono">
                        {det.keyPreview}
                      </div>
                    </div>
                  </div>
                  <Badge
                    variant="outline"
                    className={cn(
                      "text-[10px]",
                      det.confidence >= 0.9
                        ? "border-success/30 text-success"
                        : det.confidence >= 0.7
                        ? "border-warning/30 text-warning"
                        : "border-destructive/30 text-destructive"
                    )}
                  >
                    {(det.confidence * 100).toFixed(0)}% confidence
                  </Badge>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Stored Keys */}
      <Card className="border-border">
        <CardHeader className="pb-3">
          <CardTitle className="flex items-center gap-2 text-sm">
            <Shield className="h-4 w-4 text-primary" />
            Stored Keys ({storedKeys.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {storedKeys.length === 0 ? (
            <p className="text-xs text-muted-foreground text-center py-6">
              No keys stored yet. Paste and detect keys above.
            </p>
          ) : (
            <div className="space-y-2">
              {storedKeys.map((key) => (
                <div
                  key={key.id}
                  className="flex items-center justify-between p-3 rounded-lg border border-border bg-background/50"
                >
                  <div className="flex items-center gap-3">
                    <Key className="h-4 w-4 text-muted-foreground" />
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium">{key.service}</span>
                        {key.isValid === true && (
                          <CheckCircle className="h-3 w-3 text-success" />
                        )}
                        {key.isValid === false && (
                          <XCircle className="h-3 w-3 text-destructive" />
                        )}
                      </div>
                      <div className="text-xs text-muted-foreground font-mono">
                        {showKeys[key.id] ? key.keyPreview : `••••••••${key.lastFour}`}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7"
                      onClick={() => toggleKeyVisibility(key.id)}
                    >
                      {showKeys[key.id] ? (
                        <EyeOff className="h-3 w-3" />
                      ) : (
                        <Eye className="h-3 w-3" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7"
                      onClick={() => handleVerify(key.id)}
                      disabled={verifying === key.id}
                    >
                      {verifying === key.id ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <ShieldCheck className="h-3 w-3" />
                      )}
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-destructive"
                      onClick={() => onDelete(key.id)}
                    >
                      <Trash2 className="h-3 w-3" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
