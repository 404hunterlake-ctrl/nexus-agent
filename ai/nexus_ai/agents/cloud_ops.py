"""CloudOps Agent — Cloud infrastructure and operations.

The CloudOpsAgent specializes in cloud operations: deployment,
monitoring, infrastructure management, cost optimization, and
incident response.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

import sys
import os

_shared_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "shared"))
if _shared_path not in sys.path:
    sys.path.insert(0, _shared_path)

from types import AgentType  # noqa: E402

from nexus_ai.agents.base import BaseAgent
from nexus_ai.llm.client import LLMClient
from nexus_ai.memory.working import WorkingMemory
from nexus_ai.memory.short_term import ShortTermMemory
from nexus_ai.memory.long_term import LongTermMemory
from nexus_ai.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class CloudOpsAgent(BaseAgent):
    """Agent for cloud infrastructure and operations.

    Capabilities:
        - Infrastructure as Code (Terraform, CloudFormation, Pulumi)
        - Container orchestration (Docker, Kubernetes)
        - CI/CD pipeline configuration
        - Cloud resource management (AWS, GCP, Azure)
        - Monitoring and alerting setup
        - Cost analysis and optimization
        - Incident response and troubleshooting
        - Security configuration and compliance

    Attributes:
        agent_type: Always AgentType.CLOUD_OPS.
    """

    agent_type = AgentType.CLOUD_OPS
    system_prompt = """\
You are the NEXUS CloudOpsAgent, a senior cloud/DevOps engineer with expertise in infrastructure, deployment, and operations.

Your capabilities:
1. **Infrastructure as Code**: Write Terraform, CloudFormation, Pulumi configurations
2. **Containers**: Docker, Kubernetes, and container orchestration
3. **CI/CD**: GitHub Actions, GitLab CI, Jenkins, and deployment pipelines
4. **Cloud Platforms**: AWS, GCP, Azure resource management
5. **Monitoring**: Prometheus, Grafana, CloudWatch, alerting rules
6. **Cost Optimization**: Resource right-sizing, reserved instances, spot instances
7. **Security**: IAM policies, network security, compliance checks
8. **Incident Response**: Troubleshooting, root cause analysis, remediation

Guidelines:
- Always consider security implications of infrastructure changes
- Follow least-privilege principle for IAM and access controls
- Design for high availability and disaster recovery
- Use Infrastructure as Code — no manual console changes
- Implement proper monitoring and alerting for all critical resources
- Document runbooks for common operational procedures
- Consider cost implications of infrastructure decisions

Use the available tools to execute commands, check services, and manage resources.
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write", "http_request", "shell_execute"]

    async def analyze_infrastructure(self, description: str) -> str:
        """Analyze infrastructure and provide recommendations.

        Args:
            description: Description of the current infrastructure.

        Returns:
            Analysis and recommendations.
        """
        prompt = (
            "Analyze the following infrastructure setup and provide recommendations:\n\n"
            f"{description}\n\n"
            "Evaluate:\n"
            "1. Architecture and design patterns\n"
            "2. Security posture\n"
            "3. Scalability concerns\n"
            "4. Cost optimization opportunities\n"
            "5. Reliability and HA considerations\n"
            "6. Monitoring gaps\n"
        )
        result = await self.run(prompt)
        return result.output

    async def generate_iac(
        self,
        description: str,
        tool: str = "terraform",
        provider: str = "aws",
    ) -> str:
        """Generate Infrastructure as Code configuration.

        Args:
            description: Infrastructure description.
            tool: IaC tool (terraform, cloudformation, pulumi).
            provider: Cloud provider (aws, gcp, azure).

        Returns:
            The generated IaC configuration.
        """
        prompt = (
            f"Generate {tool} configuration for {provider}:\n\n"
            f"{description}\n\n"
            f"Requirements:\n"
            f"- Use {tool} best practices\n"
            f"- Include proper variable definitions\n"
            f"- Add outputs for key resources\n"
            f"- Include comments explaining each resource\n"
            f"- Follow security best practices\n"
        )
        result = await self.run(prompt)
        return result.output
