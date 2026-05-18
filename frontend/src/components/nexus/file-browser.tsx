// ============================================================================
// File Browser Component — AI Storage Drive file manager
// ============================================================================

"use client";

import { useState, useCallback } from "react";
import { cn } from "@/lib/utils";
import type { StorageFile } from "@/lib/nexus/types";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Folder,
  File,
  FileText,
  Image,
  Code,
  Download,
  Trash2,
  MoreVertical,
  Search,
  Upload,
  ChevronRight,
  ArrowLeft,
  Grid3X3,
  List,
  Bot,
  User,
} from "lucide-react";

interface FileBrowserProps {
  files: StorageFile[];
  onNavigate: (folderId: string | undefined) => void;
  onUpload: (files: FileList) => void;
  onDelete: (fileId: string) => void;
  onSearch: (query: string) => void;
  currentPath: string;
  parentFolderId?: string;
}

function getFileIcon(mimeType?: string) {
  if (!mimeType) return File;
  if (mimeType.startsWith("image/")) return Image;
  if (mimeType.startsWith("text/") || mimeType.includes("json") || mimeType.includes("yaml") || mimeType.includes("markdown"))
    return FileText;
  if (mimeType.includes("javascript") || mimeType.includes("typescript") || mimeType.includes("python") || mimeType.includes("rust"))
    return Code;
  return File;
}

function formatFileSize(bytes: number) {
  if (bytes === 0) return "—";
  if (bytes < 1024) return `${bytes}B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)}KB`;
  return `${(bytes / 1048576).toFixed(1)}MB`;
}

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function FileBrowser({
  files,
  onNavigate,
  onUpload,
  onDelete,
  onSearch,
  currentPath,
  parentFolderId,
}: FileBrowserProps) {
  const [viewMode, setViewMode] = useState<"grid" | "list">("list");
  const [searchQuery, setSearchQuery] = useState("");
  const [isDragOver, setIsDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<string | null>(null);

  const handleSearch = useCallback(
    (query: string) => {
      setSearchQuery(query);
      onSearch(query);
    },
    [onSearch]
  );

  const folders = files.filter((f) => f.type === "folder");
  const fileList = files.filter((f) => f.type === "file");

  return (
    <Card className="border-border h-full flex flex-col">
      <CardHeader className="pb-3">
        {/* Toolbar */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 min-w-0">
            {parentFolderId && (
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7 shrink-0"
                onClick={() => onNavigate(parentFolderId)}
              >
                <ArrowLeft className="h-4 w-4" />
              </Button>
            )}
            <div className="flex items-center gap-1 text-sm text-muted-foreground min-w-0">
              <Folder className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{currentPath || "/root"}</span>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <div className="relative">
              <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-3.5 w-3.5 text-muted-foreground" />
              <Input
                value={searchQuery}
                onChange={(e) => handleSearch(e.target.value)}
                placeholder="Search files..."
                className="pl-7 h-7 w-40 text-xs"
              />
            </div>

            <Button
              variant="ghost"
              size="icon"
              className={cn("h-7 w-7", viewMode === "grid" && "bg-muted")}
              onClick={() => setViewMode("grid")}
            >
              <Grid3X3 className="h-3.5 w-3.5" />
            </Button>
            <Button
              variant="ghost"
              size="icon"
              className={cn("h-7 w-7", viewMode === "list" && "bg-muted")}
              onClick={() => setViewMode("list")}
            >
              <List className="h-3.5 w-3.5" />
            </Button>

            <Button
              variant="outline"
              size="sm"
              className="h-7 gap-1.5 text-xs"
              onClick={() => {
                const input = document.createElement("input");
                input.type = "file";
                input.multiple = true;
                input.onchange = (e) => {
                  if (e.target.files) onUpload(e.target.files);
                };
                input.click();
              }}
            >
              <Upload className="h-3.5 w-3.5" />
              Upload
            </Button>
          </div>
        </div>
      </CardHeader>

      <CardContent
        className="flex-1 overflow-y-auto custom-scrollbar"
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragOver(true);
        }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setIsDragOver(false);
          if (e.dataTransfer.files.length > 0) onUpload(e.dataTransfer.files);
        }}
      >
        {isDragOver && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-background/80 border-2 border-dashed border-primary rounded-lg">
            <div className="text-center">
              <Upload className="h-8 w-8 mx-auto text-primary mb-2" />
              <p className="text-sm text-primary font-medium">Drop files here</p>
            </div>
          </div>
        )}

        {files.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-muted-foreground">
            <Folder className="h-12 w-12 mb-3 opacity-30" />
            <p className="text-sm">This folder is empty</p>
            <p className="text-xs mt-1">Drop files here or click Upload</p>
          </div>
        ) : viewMode === "list" ? (
          <div className="space-y-0.5">
            {/* List Header */}
            <div className="grid grid-cols-[1fr_100px_100px_160px_40px] gap-2 px-3 py-1.5 text-[10px] text-muted-foreground uppercase tracking-wider border-b border-border">
              <span>Name</span>
              <span>Size</span>
              <span>Created By</span>
              <span>Modified</span>
              <span />
            </div>
            {/* Folders */}
            {folders.map((folder) => (
              <button
                key={folder.id}
                className="w-full grid grid-cols-[1fr_100px_100px_160px_40px] gap-2 px-3 py-2 text-left rounded-md hover:bg-muted/50 transition-colors items-center"
                onClick={() => onNavigate(folder.id)}
              >
                <div className="flex items-center gap-2">
                  <Folder className="h-4 w-4 text-warning shrink-0" />
                  <span className="text-sm truncate">{folder.name}</span>
                </div>
                <span className="text-xs text-muted-foreground">—</span>
                <div className="flex items-center gap-1 text-xs text-muted-foreground">
                  {folder.createdBy.startsWith("agent-") ? (
                    <Bot className="h-3 w-3" />
                  ) : (
                    <User className="h-3 w-3" />
                  )}
                  <span className="truncate">{folder.createdBy.split("-").pop()}</span>
                </div>
                <span className="text-xs text-muted-foreground">{formatDate(folder.updatedAt)}</span>
                <span />
              </button>
            ))}
            {/* Files */}
            {fileList.map((file) => {
              const Icon = getFileIcon(file.mimeType);
              return (
                <div
                  key={file.id}
                  className={cn(
                    "grid grid-cols-[1fr_100px_100px_160px_40px] gap-2 px-3 py-2 rounded-md transition-colors items-center",
                    selectedFile === file.id ? "bg-primary/10" : "hover:bg-muted/50"
                  )}
                  onClick={() => setSelectedFile(file.id)}
                >
                  <div className="flex items-center gap-2">
                    <Icon className="h-4 w-4 text-muted-foreground shrink-0" />
                    <span className="text-sm truncate">{file.name}</span>
                  </div>
                  <span className="text-xs text-muted-foreground font-mono">
                    {formatFileSize(file.size)}
                  </span>
                  <div className="flex items-center gap-1 text-xs text-muted-foreground">
                    {file.createdBy.startsWith("agent-") ? (
                      <Bot className="h-3 w-3" />
                    ) : (
                      <User className="h-3 w-3" />
                    )}
                    <span className="truncate">{file.createdBy.split("-").pop()}</span>
                  </div>
                  <span className="text-xs text-muted-foreground">{formatDate(file.updatedAt)}</span>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="ghost" size="icon" className="h-6 w-6">
                        <MoreVertical className="h-3 w-3" />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end" className="w-36">
                      <DropdownMenuItem className="text-xs gap-2">
                        <Download className="h-3 w-3" /> Download
                      </DropdownMenuItem>
                      <DropdownMenuItem
                        className="text-xs gap-2 text-destructive"
                        onClick={() => onDelete(file.id)}
                      >
                        <Trash2 className="h-3 w-3" /> Delete
                      </DropdownMenuItem>
                    </DropdownMenuContent>
                  </DropdownMenu>
                </div>
              );
            })}
          </div>
        ) : (
          /* Grid View */
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 gap-3">
            {folders.map((folder) => (
              <button
                key={folder.id}
                className="flex flex-col items-center gap-2 p-3 rounded-lg border border-border hover:border-primary/30 hover:bg-muted/30 transition-colors"
                onClick={() => onNavigate(folder.id)}
              >
                <Folder className="h-8 w-8 text-warning" />
                <span className="text-xs text-center truncate w-full">{folder.name}</span>
              </button>
            ))}
            {fileList.map((file) => {
              const Icon = getFileIcon(file.mimeType);
              return (
                <div
                  key={file.id}
                  className={cn(
                    "flex flex-col items-center gap-2 p-3 rounded-lg border transition-colors cursor-pointer",
                    selectedFile === file.id
                      ? "border-primary/50 bg-primary/5"
                      : "border-border hover:border-primary/30 hover:bg-muted/30"
                  )}
                  onClick={() => setSelectedFile(file.id)}
                >
                  <Icon className="h-8 w-8 text-muted-foreground" />
                  <span className="text-xs text-center truncate w-full">{file.name}</span>
                  <span className="text-[10px] text-muted-foreground">
                    {formatFileSize(file.size)}
                  </span>
                </div>
              );
            })}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
