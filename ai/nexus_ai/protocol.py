"""NEXUS Protocol Types — Re-exports shared types for internal use.

This module imports the shared protocol types from shared/types.py and
re-exports them under the `nexus_ai` namespace to avoid shadowing
Python's built-in `types` module.
"""

import importlib.util
import os

# Load the shared types module via importlib to avoid the name collision
# with Python's built-in `types` module
_shared_path = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "shared")
)
_types_path = os.path.join(_shared_path, "types.py")

_spec = importlib.util.spec_from_file_location("nexus_shared_types", _types_path)
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)

# Re-export all protocol types
MessageType = _module.MessageType
TaskType = _module.TaskType
Priority = _module.Priority
TaskStatus = _module.TaskStatus
AgentType = _module.AgentType
AgentStatus = _module.AgentStatus
SwarmType = _module.SwarmType
SwarmStatus = _module.SwarmStatus
ModelTier = _module.ModelTier
ModelStrength = _module.ModelStrength
EndpointType = _module.EndpointType
KeyType = _module.KeyType
FactType = _module.FactType
MicroAgentType = _module.MicroAgentType
NexusMessage = _module.NexusMessage
TaskRequest = _module.TaskRequest
TaskResult = _module.TaskResult
AgentInfo = _module.AgentInfo
SwarmInfo = _module.SwarmInfo
ModelInfo = _module.ModelInfo
VaultEntry = _module.VaultEntry
StorageFile = _module.StorageFile
MemoryFact = _module.MemoryFact
TrustAction = _module.TrustAction
MicroAgentConfig = _module.MicroAgentConfig
FreeTierStatus = _module.FreeTierStatus
APIKeyDetection = _module.APIKeyDetection

__all__ = [
    "MessageType",
    "TaskType",
    "Priority",
    "TaskStatus",
    "AgentType",
    "AgentStatus",
    "SwarmType",
    "SwarmStatus",
    "ModelTier",
    "ModelStrength",
    "EndpointType",
    "KeyType",
    "FactType",
    "MicroAgentType",
    "NexusMessage",
    "TaskRequest",
    "TaskResult",
    "AgentInfo",
    "SwarmInfo",
    "ModelInfo",
    "VaultEntry",
    "StorageFile",
    "MemoryFact",
    "TrustAction",
    "MicroAgentConfig",
    "FreeTierStatus",
    "APIKeyDetection",
]
