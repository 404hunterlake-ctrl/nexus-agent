// ============================================================================
// Vault View — API Key Dumper + vault management
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import type { APIKey, KeyDetection } from "@/lib/nexus/types";
import { KeyDumper } from "@/components/nexus/key-dumper";
import { Shield } from "lucide-react";

// Mock stored keys
const INITIAL_KEYS: APIKey[] = [
  { id: "k1", service: "OpenAI", keyPreview: "sk-proj...a7Kx", lastFour: "a7Kx", isValid: true, verifiedAt: new Date(Date.now() - 3600000).toISOString(), createdAt: new Date(Date.now() - 86400000).toISOString(), confidence: 0.95 },
  { id: "k2", service: "Anthropic", keyPreview: "sk-ant-...m3Pq", lastFour: "m3Pq", isValid: true, verifiedAt: new Date(Date.now() - 7200000).toISOString(), createdAt: new Date(Date.now() - 172800000).toISOString(), confidence: 0.95 },
  { id: "k3", service: "Google AI", keyPreview: "AIzaS...9wLd", lastFour: "9wLd", isValid: undefined, verifiedAt: undefined, createdAt: new Date(Date.now() - 259200000).toISOString(), confidence: 0.93 },
  { id: "k4", service: "Groq", keyPreview: "gsk_...7bNx", lastFour: "7bNx", isValid: false, verifiedAt: new Date(Date.now() - 43200000).toISOString(), createdAt: new Date(Date.now() - 345600000).toISOString(), confidence: 0.92 },
  { id: "k5", service: "GitHub", keyPreview: "ghp_...2mKr", lastFour: "2mKr", isValid: true, verifiedAt: new Date(Date.now() - 14400000).toISOString(), createdAt: new Date(Date.now() - 432000000).toISOString(), confidence: 0.95 },
];

export function VaultView() {
  const [storedKeys, setStoredKeys] = useState<APIKey[]>(INITIAL_KEYS);

  const handleDetect = useCallback(async (text: string): Promise<KeyDetection[]> => {
    // Simulate API call delay
    await new Promise((resolve) => setTimeout(resolve, 1000));
    return [];
  }, []);

  const handleStore = useCallback(async (detections: KeyDetection[], _rawText: string): Promise<void> => {
    await new Promise((resolve) => setTimeout(resolve, 500));
    const newKeys: APIKey[] = detections.map((det, i) => ({
      id: `k-new-${Date.now()}-${i}`,
      service: det.service,
      keyPreview: det.keyPreview,
      lastFour: det.keyPreview.slice(-4),
      isValid: undefined,
      createdAt: new Date().toISOString(),
      confidence: det.confidence,
    }));
    setStoredKeys((prev) => [...prev, ...newKeys]);
  }, []);

  const handleVerify = useCallback(async (keyId: string): Promise<boolean> => {
    // Simulate verification
    await new Promise((resolve) => setTimeout(resolve, 1500));
    const isValid = Math.random() > 0.3;
    setStoredKeys((prev) =>
      prev.map((k) =>
        k.id === keyId
          ? { ...k, isValid, verifiedAt: new Date().toISOString() }
          : k
      )
    );
    return isValid;
  }, []);

  const handleDelete = useCallback((keyId: string) => {
    setStoredKeys((prev) => prev.filter((k) => k.id !== keyId));
  }, []);

  return (
    <div className="space-y-4 max-w-3xl">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Shield className="h-6 w-6 text-primary" />
          API Key Vault
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Securely store and manage your API keys. Auto-detect services from pasted text.
        </p>
      </div>

      {/* Key Dumper */}
      <KeyDumper
        storedKeys={storedKeys}
        onDetect={handleDetect}
        onStore={handleStore}
        onVerify={handleVerify}
        onDelete={handleDelete}
      />
    </div>
  );
}
