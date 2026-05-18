# NEXUS — Multi-AI Agent Platform

```
╔══════════════════════════════════════════════════╗
║            N E X U S                             ║
║     Multi-AI Agent Platform · Central Nervous    ║
║               System v0.1.0                      ║
╚══════════════════════════════════════════════════╝
```

## Architecture

NEXUS is a multi-AI agent orchestration platform built with a microservices architecture. It coordinates multiple AI agents, manages LLM model routing with free-tier optimization, and provides secure storage for API keys and agent-generated files.

### Service Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Next.js    │────▶│  Rust Core  │◀────│  Go Swarms  │
│  Frontend    │     │  (Orchestr.)│     │  (Clusters) │
│  :3000       │     │  :7000/8081 │     │  :7001      │
└─────────────┘     └──────┬──────┘     └─────────────┘
                           │
                    ┌──────▼──────┐
                    │  Python AI  │
                    │  (LLM/Skills)│
                    │  :7002      │
                    └─────────────┘
```

### Services

| Service | Language | Port | Description |
|---------|----------|------|-------------|
| **Core** | Rust (Axum) | 7000 (HTTP), 8081 (WS) | Central orchestration, routing, persistence, auth |
| **Swarms** | Go | 7001 | Concurrent agent clusters for parallel tasks |
| **AI** | Python | 7002 | LLM inference, skill execution, RAG |
| **Frontend** | Next.js 16 | 3000 | Dark-themed web UI with real-time updates |

### Key Features

- **Multi-Agent Orchestration** — Coordinate multiple AI agents with intelligent task routing
- **Model Router** — Automatic free-tier window tracking, rate limiting, and fallback routing
- **AI Storage Drive** — Shared file storage between agents and users
- **API Key Vault** — Auto-detect, encrypt, and verify API keys from pasted text
- **Trust System** — Per-agent trust scores with granular permission categories
- **Micro Agents** — Scheduled background tasks (cron, interval, webhook, manual)
- **Real-time Updates** — WebSocket-powered live status and chat streaming
- **Swarm Intelligence** — Coordinated agent groups for complex multi-step tasks

## Quick Start

### Docker Compose (Recommended)

```bash
# Clone and navigate
cd nexus-agent

# Set required environment variables
cp .env.example .env
# Edit .env with your API keys

# Build and start all services
docker compose up -d

# View logs
docker compose logs -f

# Access the UI
open http://localhost:3000
```

### Development Mode

```bash
# Start core (Rust)
cd core && cargo run

# Start swarms (Go)
cd swarms && go run ./cmd/main.go

# Start AI layer (Python)
cd ai && pip install -r requirements.txt && python -m nexus_ai

# Start frontend (Next.js)
cd frontend && bun install && bun run dev
```

### Using Make

```bash
make dev          # Start all services in development
make build        # Build all Docker images
make up           # Start all services via Docker Compose
make down         # Stop all services
make logs         # Follow all service logs
make clean        # Remove build artifacts and volumes
```

## Project Structure

```
nexus-agent/
├── core/                    # Rust core service
│   ├── src/
│   │   ├── main.rs          # Entry point
│   │   ├── server.rs        # Axum HTTP + WebSocket
│   │   ├── config.rs        # Configuration from env
│   │   ├── router/          # API routes, middleware, WebSocket
│   │   ├── model_router/    # Model registry, routing, rate limiting
│   │   ├── vault/           # API key encryption, detection, storage
│   │   ├── storage/         # AI Storage Drive
│   │   ├── security/        # Trust system, sandbox, permissions
│   │   ├── micro/           # Micro agent scheduler and factory
│   │   ├── memory/          # Short-term, working, long-term memory
│   │   ├── ipc/             # Inter-process communication
│   │   ├── db/              # SQLite database layer
│   │   └── shared/          # Shared protocol types
│   └── Cargo.toml
│
├── swarms/                  # Go swarms service
│   ├── cmd/main.go          # Entry point
│   ├── internal/
│   │   ├── agent/           # Agent pool management
│   │   ├── swarm/           # Swarm types (research, scraping, analysis, custom)
│   │   ├── ipc/             # IPC client for core communication
│   │   └── config/          # Configuration
│   └── go.mod
│
├── ai/                      # Python AI service
│   ├── nexus_ai/
│   │   ├── agents/          # Agent implementations (supervisor, coder, etc.)
│   │   ├── llm/             # LLM client, streaming, free-tier management
│   │   ├── memory/          # Memory systems (short, working, long term)
│   │   ├── tools/           # Built-in and dynamic tools
│   │   ├── skills/          # Skill registry and base classes
│   │   ├── mcp/             # MCP protocol client
│   │   ├── rag/             # RAG chunker, indexer, retriever
│   │   ├── ipc/             # IPC client for core communication
│   │   └── config.py        # Configuration
│   ├── requirements.txt
│   └── pyproject.toml
│
├── frontend/                # Next.js frontend
│   ├── src/
│   │   ├── app/             # Next.js App Router pages
│   │   ├── components/
│   │   │   ├── nexus/       # NEXUS-specific components
│   │   │   └── ui/          # shadcn/ui components
│   │   ├── hooks/           # React hooks (useAgents, useModels, useWebSocket)
│   │   └── lib/
│   │       ├── nexus/       # API client, WebSocket client, types
│   │       └── utils.ts     # Utility functions
│   ├── package.json
│   └── next.config.ts
│
├── shared/                  # Shared protocol definitions
│   ├── types.ts             # TypeScript (source of truth)
│   ├── types.rs             # Rust
│   ├── types.go             # Go
│   ├── types.py             # Python
│   └── protocol.md          # Wire protocol specification
│
├── docker/                  # Docker configuration
│   ├── Dockerfile.core
│   ├── Dockerfile.swarms
│   ├── Dockerfile.ai
│   └── Dockerfile.frontend
│
├── docker-compose.yml       # Service orchestration
├── Makefile                 # Build/run commands
├── .gitignore
└── README.md                # This file
```

## Inter-Service Protocol

All services communicate using a unified JSON message protocol over Unix domain sockets (or TCP fallback). See [shared/protocol.md](shared/protocol.md) for the full specification.

### Message Envelope

```json
{
  "id": "uuid-v4",
  "source": "frontend",
  "target": "core",
  "msgType": "task",
  "payload": { ... },
  "timestamp": 1700000000000,
  "correlationId": "uuid-v4"
}
```

### Transport

- **Development**: Unix domain sockets at `/tmp/nexus/*.sock`
- **Docker/Production**: TCP with optional TLS 1.3 (mTLS)

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/agents` | GET | List all agents |
| `/api/agents/:id` | GET | Get agent details |
| `/api/agents/:id/action` | POST | Trigger agent action |
| `/api/chat/sessions` | GET/POST | List/create chat sessions |
| `/api/chat/sessions/:id/messages` | POST | Send a message |
| `/api/models` | GET | List available models |
| `/api/models/routes` | GET/PUT | Get/update routing rules |
| `/api/storage/files` | GET | List storage files |
| `/api/storage/upload` | POST | Upload file |
| `/api/storage/search` | GET | Search files |
| `/api/vault/keys` | GET/POST | List/store API keys |
| `/api/vault/detect` | POST | Detect keys in text |
| `/api/vault/keys/:id/verify` | POST | Verify a key |
| `/api/micro-agents` | GET/POST | List/create micro agents |
| `/api/stats` | GET | System statistics |

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `NEXUS_TRANSPORT` | `unix` | Transport mode: `unix` or `tcp` |
| `NEXUS_CORE_PORT` | `7000` | Core HTTP port |
| `NEXUS_SWARM_PORT` | `7001` | Swarm manager port |
| `NEXUS_PYTHON_PORT` | `7002` | Python AI layer port |
| `NEXUS_FRONTEND_PORT` | `3000` | Frontend port |
| `VAULT_ENCRYPTION_KEY` | — | Encryption key for vault (required in production) |
| `OPENAI_API_KEY` | — | OpenAI API key |
| `ANTHROPIC_API_KEY` | — | Anthropic API key |
| `GOOGLE_AI_API_KEY` | — | Google AI API key |
| `GROQ_API_KEY` | — | Groq API key |
| `RUST_LOG` | `info` | Rust log level |

## License

Proprietary — All rights reserved.
