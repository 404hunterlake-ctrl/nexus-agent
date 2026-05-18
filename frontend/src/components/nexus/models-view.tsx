// ============================================================================
// Models View — Model router management
// ============================================================================

"use client";

import { useState } from "react";
import type { AIModel, RoutingRule } from "@/lib/nexus/types";
import { ModelStatus } from "@/components/nexus/model-status";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Cpu,
  Route,
  Clock,
  ArrowRight,
  Save,
  RotateCcw,
} from "lucide-react";

// Mock routing rules
const MOCK_ROUTES: RoutingRule[] = [
  { id: "r1", taskType: "code_generation", preferredModel: "claude-3.5-sonnet", fallbackModel: "gpt-4o", priority: 1 },
  { id: "r2", taskType: "code_review", preferredModel: "claude-3.5-sonnet", fallbackModel: "gpt-4o", priority: 1 },
  { id: "r3", taskType: "research", preferredModel: "gemini-2.0-flash", fallbackModel: "gpt-4o-mini", priority: 2 },
  { id: "r4", taskType: "data_analysis", preferredModel: "gpt-4o", fallbackModel: "deepseek-v3", priority: 2 },
  { id: "r5", taskType: "writing", preferredModel: "gpt-4o-mini", fallbackModel: "gemini-2.0-flash", priority: 3 },
  { id: "r6", taskType: "orchestration", preferredModel: "gpt-4o", fallbackModel: "claude-3.5-sonnet", priority: 1 },
];

interface ModelsViewProps {
  models: AIModel[];
}

// Free tier window visualization — defined outside render
function FreeTierChart({ models }: { models: AIModel[] }) {
  const hours = Array.from({ length: 24 }, (_, i) => i);
  return (
    <div className="space-y-3">
      {models
        .filter((m) => m.freeTierWindow)
        .map((model) => {
          const window = model.freeTierWindow!;
          const startHour = window.startHour;
          const endHour = window.endHour;
          const isOvernight = startHour > endHour;

          return (
            <div key={model.id} className="space-y-1">
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium">{model.name}</span>
                <span className="text-muted-foreground font-mono">
                  {window.usedRequests}/{window.maxRequests} used
                </span>
              </div>
              <div className="flex gap-px h-6">
                {hours.map((hour) => {
                  const isFree = isOvernight
                    ? hour >= startHour || hour < endHour
                    : hour >= startHour && hour < endHour;
                  return (
                    <div
                      key={hour}
                      className={`flex-1 rounded-sm ${
                        isFree
                          ? "bg-success/40"
                          : "bg-muted/30"
                      }`}
                      title={`${hour}:00 — ${isFree ? "Free tier" : "Paid"}`}
                    />
                  );
                })}
              </div>
              <div className="flex justify-between text-[10px] text-muted-foreground">
                <span>0:00</span>
                <span>6:00</span>
                <span>12:00</span>
                <span>18:00</span>
                <span>23:00</span>
              </div>
            </div>
          );
        })}
    </div>
  );
}

export function ModelsView({ models }: ModelsViewProps) {
  const [routes, setRoutes] = useState(MOCK_ROUTES);

  const availableModels = models.filter((m) => m.status !== "offline").map((m) => m.id);

  const updateRoute = (routeId: string, field: "preferredModel" | "fallbackModel", value: string) => {
    setRoutes((prev) =>
      prev.map((r) => (r.id === routeId ? { ...r, [field]: value } : r))
    );
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Cpu className="h-6 w-6 text-primary" />
          Model Router
        </h1>
        <p className="text-sm text-muted-foreground mt-1">
          Manage AI models, free tier windows, and routing rules
        </p>
      </div>

      <Tabs defaultValue="models" className="space-y-4">
        <TabsList>
          <TabsTrigger value="models" className="gap-2">
            <Cpu className="h-3.5 w-3.5" />
            Models
          </TabsTrigger>
          <TabsTrigger value="free-tier" className="gap-2">
            <Clock className="h-3.5 w-3.5" />
            Free Tier
          </TabsTrigger>
          <TabsTrigger value="routes" className="gap-2">
            <Route className="h-3.5 w-3.5" />
            Routing
          </TabsTrigger>
        </TabsList>

        {/* Models Tab */}
        <TabsContent value="models">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {models.map((model) => (
              <ModelStatus key={model.id} model={model} />
            ))}
          </div>
        </TabsContent>

        {/* Free Tier Tab */}
        <TabsContent value="free-tier">
          <Card className="border-border">
            <CardHeader className="pb-3">
              <CardTitle className="flex items-center gap-2 text-sm">
                <Clock className="h-4 w-4 text-primary" />
                Free Tier Windows
              </CardTitle>
              <p className="text-xs text-muted-foreground">
                Green blocks indicate free tier availability (UTC time)
              </p>
            </CardHeader>
            <CardContent>
              <FreeTierChart models={models} />
            </CardContent>
          </Card>
        </TabsContent>

        {/* Routing Tab */}
        <TabsContent value="routes">
          <Card className="border-border">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-sm">
                  <Route className="h-4 w-4 text-primary" />
                  Task → Model Routing
                </CardTitle>
                <Button variant="outline" size="sm" className="gap-2 text-xs">
                  <RotateCcw className="h-3 w-3" />
                  Reset to Defaults
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {routes.map((route) => (
                  <div
                    key={route.id}
                    className="flex items-center gap-3 p-3 rounded-lg border border-border bg-background/50"
                  >
                    <Badge
                      variant="outline"
                      className="text-xs shrink-0 min-w-[120px] justify-center"
                    >
                      {route.taskType.replace(/_/g, " ")}
                    </Badge>

                    <Select
                      value={route.preferredModel}
                      onValueChange={(v) => updateRoute(route.id, "preferredModel", v)}
                    >
                      <SelectTrigger className="w-44 h-8 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {availableModels.map((m) => (
                          <SelectItem key={m} value={m} className="text-xs">
                            {m}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>

                    <ArrowRight className="h-3 w-3 text-muted-foreground shrink-0" />

                    <Select
                      value={route.fallbackModel}
                      onValueChange={(v) => updateRoute(route.id, "fallbackModel", v)}
                    >
                      <SelectTrigger className="w-44 h-8 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {availableModels.map((m) => (
                          <SelectItem key={m} value={m} className="text-xs">
                            {m}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>

                    <Badge
                      variant="secondary"
                      className="text-[10px] h-5 px-1.5 shrink-0"
                    >
                      P{route.priority}
                    </Badge>
                  </div>
                ))}
              </div>

              <div className="flex justify-end mt-4">
                <Button size="sm" className="gap-2">
                  <Save className="h-3.5 w-3.5" />
                  Save Routes
                </Button>
              </div>
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
