// ============================================================================
// Storage View — AI Storage Drive file manager
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import type { StorageFile } from "@/lib/nexus/types";
import { FileBrowser } from "@/components/nexus/file-browser";
import { HardDrive, Cloud } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

// Mock storage data
const MOCK_FILES: Record<string, StorageFile[]> = {
  root: [
    { id: "f1", name: "Projects", type: "folder", size: 0, createdBy: "user", createdAt: new Date(Date.now() - 86400000).toISOString(), updatedAt: new Date(Date.now() - 3600000).toISOString(), path: "/Projects" },
    { id: "f2", name: "Reports", type: "folder", size: 0, createdBy: "agent-scribe", createdAt: new Date(Date.now() - 172800000).toISOString(), updatedAt: new Date(Date.now() - 7200000).toISOString(), path: "/Reports" },
    { id: "f3", name: "Data", type: "folder", size: 0, createdBy: "user", createdAt: new Date(Date.now() - 259200000).toISOString(), updatedAt: new Date(Date.now() - 86400000).toISOString(), path: "/Data" },
    { id: "f4", name: "shared-config.json", type: "file", mimeType: "application/json", size: 2048, createdBy: "agent-orchestrator", createdAt: new Date(Date.now() - 3600000).toISOString(), updatedAt: new Date(Date.now() - 1800000).toISOString(), path: "/shared-config.json" },
    { id: "f5", name: "README.md", type: "file", mimeType: "text/markdown", size: 4096, createdBy: "user", createdAt: new Date(Date.now() - 7200000).toISOString(), updatedAt: new Date(Date.now() - 3600000).toISOString(), path: "/README.md" },
    { id: "f6", name: "environment.yaml", type: "file", mimeType: "text/yaml", size: 1024, createdBy: "user", createdAt: new Date(Date.now() - 14400000).toISOString(), updatedAt: new Date(Date.now() - 14400000).toISOString(), path: "/environment.yaml" },
  ],
  "f1": [
    { id: "f10", name: "market-analysis-q2.py", type: "file", mimeType: "text/x-python", size: 8192, createdBy: "agent-coder", createdAt: new Date(Date.now() - 7200000).toISOString(), updatedAt: new Date(Date.now() - 3600000).toISOString(), path: "/Projects/market-analysis-q2.py" },
    { id: "f11", name: "auth-module.ts", type: "file", mimeType: "text/typescript", size: 12288, createdBy: "agent-coder", createdAt: new Date(Date.now() - 10800000).toISOString(), updatedAt: new Date(Date.now() - 7200000).toISOString(), path: "/Projects/auth-module.ts" },
    { id: "f12", name: "dashboard-v2.tsx", type: "file", mimeType: "text/typescript", size: 15360, createdBy: "agent-coder", createdAt: new Date(Date.now() - 14400000).toISOString(), updatedAt: new Date(Date.now() - 10800000).toISOString(), path: "/Projects/dashboard-v2.tsx" },
    { id: "f13", name: "schema.sql", type: "file", mimeType: "text/x-sql", size: 3072, createdBy: "agent-analyst", createdAt: new Date(Date.now() - 18000000).toISOString(), updatedAt: new Date(Date.now() - 14400000).toISOString(), path: "/Projects/schema.sql" },
  ],
  "f2": [
    { id: "f20", name: "Q2-2025-Market-Report.pdf", type: "file", mimeType: "application/pdf", size: 245760, createdBy: "agent-scribe", createdAt: new Date(Date.now() - 3600000).toISOString(), updatedAt: new Date(Date.now() - 3600000).toISOString(), path: "/Reports/Q2-2025-Market-Report.pdf" },
    { id: "f21", name: "competitor-analysis.md", type: "file", mimeType: "text/markdown", size: 16384, createdBy: "agent-researcher", createdAt: new Date(Date.now() - 7200000).toISOString(), updatedAt: new Date(Date.now() - 5400000).toISOString(), path: "/Reports/competitor-analysis.md" },
    { id: "f22", name: "weekly-standup-notes.md", type: "file", mimeType: "text/markdown", size: 4096, createdBy: "user", createdAt: new Date(Date.now() - 86400000).toISOString(), updatedAt: new Date(Date.now() - 43200000).toISOString(), path: "/Reports/weekly-standup-notes.md" },
  ],
  "f3": [
    { id: "f30", name: "user-metrics.csv", type: "file", mimeType: "text/csv", size: 524288, createdBy: "agent-analyst", createdAt: new Date(Date.now() - 43200000).toISOString(), updatedAt: new Date(Date.now() - 21600000).toISOString(), path: "/Data/user-metrics.csv" },
    { id: "f31", name: "performance-benchmarks.json", type: "file", mimeType: "application/json", size: 98304, createdBy: "agent-analyst", createdAt: new Date(Date.now() - 86400000).toISOString(), updatedAt: new Date(Date.now() - 43200000).toISOString(), path: "/Data/performance-benchmarks.json" },
    { id: "f32", name: "sample-charts", type: "folder", size: 0, createdBy: "agent-analyst", createdAt: new Date(Date.now() - 129600000).toISOString(), updatedAt: new Date(Date.now() - 86400000).toISOString(), path: "/Data/sample-charts" },
  ],
};

const FOLDER_PATHS: Record<string, { path: string; parentId?: string }> = {
  root: { path: "/root" },
  "f1": { path: "/root/Projects", parentId: "root" },
  "f2": { path: "/root/Reports", parentId: "root" },
  "f3": { path: "/root/Data", parentId: "root" },
  "f32": { path: "/root/Data/sample-charts", parentId: "f3" },
};

export function StorageView() {
  const [currentFolder, setCurrentFolder] = useState("root");
  const [files, setFiles] = useState<StorageFile[]>(MOCK_FILES["root"]);

  const handleNavigate = useCallback((folderId: string) => {
    setCurrentFolder(folderId);
    setFiles(MOCK_FILES[folderId] || []);
  }, []);

  const handleUpload = useCallback((fileList: FileList) => {
    const newFiles: StorageFile[] = Array.from(fileList).map((file, i) => ({
      id: `upload-${Date.now()}-${i}`,
      name: file.name,
      type: "file" as const,
      mimeType: file.type || "application/octet-stream",
      size: file.size,
      createdBy: "user",
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      path: `${FOLDER_PATHS[currentFolder]?.path || "/root"}/${file.name}`,
    }));
    setFiles((prev) => [...prev, ...newFiles]);
  }, [currentFolder]);

  const handleDelete = useCallback((fileId: string) => {
    setFiles((prev) => prev.filter((f) => f.id !== fileId));
  }, []);

  const handleSearch = useCallback((query: string) => {
    if (!query.trim()) {
      setFiles(MOCK_FILES[currentFolder] || []);
      return;
    }
    // Search across all folders
    const allFiles = Object.values(MOCK_FILES).flat();
    const filtered = allFiles.filter((f) =>
      f.name.toLowerCase().includes(query.toLowerCase())
    );
    setFiles(filtered);
  }, [currentFolder]);

  const currentPath = FOLDER_PATHS[currentFolder]?.path || "/root";
  const parentFolderId = FOLDER_PATHS[currentFolder]?.parentId;

  // Calculate total storage used
  const totalSize = Object.values(MOCK_FILES)
    .flat()
    .filter((f) => f.type === "file")
    .reduce((sum, f) => sum + f.size, 0);

  return (
    <div className="space-y-4 h-full flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">AI Storage Drive</h1>
          <p className="text-sm text-muted-foreground mt-1">
            File storage shared with your AI agents
          </p>
        </div>
        <Card className="border-border">
          <CardContent className="px-4 py-2 flex items-center gap-3">
            <HardDrive className="h-4 w-4 text-muted-foreground" />
            <div className="text-xs">
              <span className="text-muted-foreground">Used</span>
              <span className="font-mono ml-1">{(totalSize / 1048576).toFixed(1)}MB</span>
              <span className="text-muted-foreground ml-1">/ 5GB</span>
            </div>
            <Cloud className="h-4 w-4 text-primary" />
          </CardContent>
        </Card>
      </div>

      {/* File Browser */}
      <div className="flex-1 min-h-0">
        <FileBrowser
          files={files}
          onNavigate={handleNavigate}
          onUpload={handleUpload}
          onDelete={handleDelete}
          onSearch={handleSearch}
          currentPath={currentPath}
          parentFolderId={parentFolderId}
        />
      </div>
    </div>
  );
}
