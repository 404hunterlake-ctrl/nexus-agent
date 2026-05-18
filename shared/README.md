# NEXUS Shared Protocol Types

This directory contains the **shared type definitions** used by all NEXUS services
to communicate. These types define the message protocol between the four language
runtimes in the NEXUS multi-AI agent platform.

## Architecture Overview

```
┌──────────────┐     ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
│  Next.js     │     │  Rust Core   │     │  Go Swarms   │     │  Python AI   │
│  Frontend    │◄───►│  (Orchestr.) │◄───►│  (Clusters)  │     │  (LLM Layer) │
│  TypeScript  │     │  types.rs    │     │  types.go    │     │  types.py    │
│  types.ts    │     │              │     │              │     │              │
└──────────────┘     └──────┬───────┘     └──────────────┘     └──────────────┘
                            │
                     Unix Domain Socket
                     (or TCP fallback)
                     JSON over Length-Prefixed Frames
```

## Files

| File           | Language   | Purpose                                         |
|----------------|------------|--------------------------------------------------|
| `types.ts`     | TypeScript | **Source of truth** — used by Next.js frontend   |
| `types.rs`     | Rust       | Used by the core orchestration service           |
| `types.go`     | Go         | Used by the swarm manager and agent clusters     |
| `types.py`     | Python     | Used by the AI layer (Pydantic models)           |
| `protocol.md`  | —          | Detailed wire protocol specification             |
| `README.md`    | —          | This file                                        |

## Type Summary

### Core Message

| Type           | Description                                           |
|----------------|-------------------------------------------------------|
| `NexusMessage` | Universal message envelope for all inter-service comms |

### Task Lifecycle

| Type           | Description                                           |
|----------------|-------------------------------------------------------|
| `TaskRequest`  | A unit of work to be processed by an agent or swarm   |
| `TaskResult`   | Result returned after a task completes or fails        |

### Agent & Swarm Management

| Type           | Description                                           |
|----------------|-------------------------------------------------------|
| `AgentInfo`    | Describes a single agent instance                     |
| `SwarmInfo`    | Describes a coordinated group of agents               |

### Model & LLM

| Type              | Description                                        |
|-------------------|----------------------------------------------------|
| `ModelInfo`       | Describes an LLM model available to the system     |
| `FreeTierStatus`  | Tracks usage of a free-tier model's rate window    |

### Security & Storage

| Type              | Description                                        |
|-------------------|----------------------------------------------------|
| `VaultEntry`      | Stores an encrypted credential                     |
| `TrustAction`     | Defines the trust policy for action categories     |
| `APIKeyDetection` | Represents a discovered API key in a codebase      |
| `StorageFile`     | Represents a file in the shared storage system     |

### Knowledge & Memory

| Type           | Description                                           |
|----------------|-------------------------------------------------------|
| `MemoryFact`   | A piece of knowledge the system has learned           |

### Micro Agents

| Type                | Description                                      |
|---------------------|--------------------------------------------------|
| `MicroAgentConfig`  | Defines a background micro-agent with scheduling |

## Enum Summary

| Enum              | Values                                                                                     |
|-------------------|--------------------------------------------------------------------------------------------|
| `MessageType`     | `task`, `result`, `error`, `status`, `heartbeat`, `command`, `query`                       |
| `TaskType`        | `code`, `research`, `analysis`, `creative`, `scraping`, `monitoring`, `tool_creation`, `skill_creation`, `general` |
| `Priority`        | `low`, `medium`, `high`, `critical`                                                        |
| `TaskStatus`      | `success`, `partial`, `failed`, `queued`, `running`                                        |
| `AgentType`       | `main`, `supervisor`, `coder`, `developer`, `cloud_ops`, `mcp_manager`, `tool_smith`, `skill_smith`, `data_analyst`, `security_guard`, `sandbox`, `micro` |
| `AgentStatus`     | `idle`, `working`, `failed`, `offline`                                                     |
| `SwarmType`       | `research`, `scraping`, `analysis`, `custom`                                               |
| `SwarmStatus`     | `idle`, `active`, `completed`, `failed`                                                    |
| `ModelTier`       | `free_unlimited`, `free_windowed`, `free_credit`, `paid`                                   |
| `ModelStrength`   | `code`, `reasoning`, `creative`, `analysis`, `fast`, `general`                             |
| `EndpointType`    | `api`, `web_interface`                                                                     |
| `KeyType`         | `api_key`, `oauth_token`, `ssh_key`, `password`                                            |
| `FactType`        | `preference`, `pattern`, `relationship`, `context`, `skill`                                |
| `MicroAgentType`  | `daily_briefing`, `health_monitor`, `cron_runner`, `script_writer`, `workflow_engine`, `log_watcher`, `cost_tracker`, `backup_manager`, `security_scanner`, `email_processor`, `sync_agent`, `metric_collector`, `update_checker`, `memory_pruner`, `custom` |

## Cross-Language Conventions

All four language implementations follow these conventions to ensure JSON
serialization is identical across the system:

| Convention        | TypeScript | Rust         | Go           | Python             |
|-------------------|------------|--------------|--------------|--------------------|
| JSON field names  | camelCase  | camelCase*   | camelCase**  | camelCase***       |
| Enum JSON values  | snake_case | snake_case*  | snake_case   | snake_case         |
| Optional fields   | `?`        | `Option<T>`  | `*T` + omitempty | `Optional[T]`  |
| Integer types     | `number`   | `u32`/`u64`/`i64` | `uint32`/`uint64`/`int64` | `int` |
| Float types       | `number`   | `f64`        | `float64`    | `float`            |
| Timestamps        | `number`   | `i64`        | `int64`      | `int`              |
| String dates      | `string`   | `String`     | `string`     | `str`              |

**Notes:**
- \* Rust uses `#[serde(rename_all = "camelCase")]` on structs and `#[serde(rename_all = "snake_case")]` on enums
- \*\* Go uses `json:"fieldName"` struct tags with explicit camelCase names
- \*\*\* Python uses Pydantic `Field(alias="camelCase")` with `model_config = {"populate_by_name": True}`

## How to Use

### TypeScript (Frontend)

```typescript
import { NexusMessage, TaskRequest, MessageType, TaskType, Priority } from './shared/types';

const task: TaskRequest = {
  id: crypto.randomUUID(),
  taskType: TaskType.Code,
  prompt: "Write a REST API in Rust",
  priority: Priority.High,
  context: null,
  timeoutMs: 60000,
};

const message: NexusMessage = {
  id: crypto.randomUUID(),
  source: "frontend",
  target: "core",
  msgType: MessageType.Task,
  payload: task as unknown as Record<string, unknown>,
  timestamp: Date.now(),
  correlationId: crypto.randomUUID(),
};
```

### Rust (Core)

```rust
use crate::shared::{NexusMessage, TaskRequest, MessageType, TaskType, Priority};

let task = TaskRequest {
    id: uuid::Uuid::new_v4().to_string(),
    task_type: TaskType::Code,
    prompt: "Write a REST API".to_string(),
    priority: Priority::High,
    preferred_model: None,
    context: serde_json::json!(null),
    parent_task_id: None,
    timeout_ms: 60000,
};

let message = NexusMessage {
    id: uuid::Uuid::new_v4().to_string(),
    source: "core".to_string(),
    target: "python-ai".to_string(),
    msg_type: MessageType::Task,
    payload: serde_json::to_value(&task)
        .unwrap()
        .as_object()
        .unwrap()
        .clone()
        .into_iter()
        .collect(),
    timestamp: chrono::Utc::now().timestamp_millis(),
    correlation_id: uuid::Uuid::new_v4().to_string(),
};
```

### Go (Swarm Manager)

```go
import nexus "nexus-agent/shared"

task := nexus.TaskRequest{
    ID:        uuid.New().String(),
    TaskType:  nexus.TaskTypeCode,
    Prompt:    "Write a REST API",
    Priority:  nexus.PriorityHigh,
    Context:   nil,
    TimeoutMs: 60000,
}
```

### Python (AI Layer)

```python
from shared.types import TaskRequest, TaskType, Priority

task = TaskRequest(
    id=str(uuid.uuid4()),
    taskType=TaskType.CODE,
    prompt="Write a REST API",
    priority=Priority.HIGH,
    context=None,
    timeoutMs=60000,
)
# Serialize with camelCase aliases:
json_str = task.model_dump_json(by_alias=True)
```

## Making Changes

When modifying shared types:

1. **Always start with `types.ts`** — it is the source of truth
2. Update `types.rs`, `types.go`, and `types.py` to match
3. Run cross-language serialization tests to verify JSON compatibility
4. Update `protocol.md` if the wire format changes
5. Bump the protocol version in `protocol.md` for breaking changes

## Testing

Each service should include a serialization test that verifies round-trip
encoding/decoding of all types produces identical JSON. This ensures the
four language implementations stay in sync.
