"""
NEXUS AI Layer — Python Intelligence Engine
=============================================

The Python AI layer provides the multi-agent orchestration, LLM integration,
tool management, and reasoning capabilities for the NEXUS platform.

Modules:
    - llm: Unified LLM client, provider registry, free-tier rotation, streaming
    - agents: ReAct-based agents with specialized capabilities
    - tools: Tool registry, built-in tools, dynamic tool creation
    - skills: Skill registry and base skill class
    - mcp: MCP protocol client and server discovery
    - memory: Working, short-term, and long-term memory systems
    - ipc: Unix socket IPC client to Rust core
    - rag: Document indexing, retrieval, and chunking
"""

__version__ = "0.1.0"
