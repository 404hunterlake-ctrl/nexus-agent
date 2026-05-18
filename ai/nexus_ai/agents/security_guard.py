"""Security Guard Agent — Security analysis and auditing.

The SecurityGuardAgent specializes in identifying security vulnerabilities,
reviewing code for security issues, checking configurations, and
providing security recommendations.
"""

from __future__ import annotations

import logging
import re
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


# Common security vulnerability patterns
SECURITY_PATTERNS = {
    "sql_injection": {
        "pattern": r"(?:SELECT|INSERT|UPDATE|DELETE|DROP).*\+\s*(?:request|input|user|param)",
        "severity": "critical",
        "description": "Potential SQL injection — string concatenation in SQL query",
    },
    "hardcoded_secret": {
        "pattern": r'(?:password|secret|api_key|token)\s*[=:]\s*["\'][^"\']{8,}["\']',
        "severity": "critical",
        "description": "Hardcoded secret/credential detected",
    },
    "command_injection": {
        "pattern": r"(?:os\.system|subprocess\.(?:call|run|Popen)).*\+\s*(?:input|request|user)",
        "severity": "critical",
        "description": "Potential command injection — user input in system command",
    },
    "eval_usage": {
        "pattern": r"\beval\s*\(",
        "severity": "high",
        "description": "Use of eval() — potential code injection risk",
    },
    "insecure_deserialization": {
        "pattern": r"pickle\.loads?\s*\(",
        "severity": "high",
        "description": "Insecure deserialization with pickle",
    },
    "weak_hash": {
        "pattern": r"(?:hashlib\.(?:md5|sha1)|MD5|SHA1)\s*\(",
        "severity": "medium",
        "description": "Weak hash algorithm (MD5/SHA1) — use SHA-256 or stronger",
    },
    "http_url": {
        "pattern": r"http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0)",
        "severity": "low",
        "description": "Non-HTTPS URL — data transmitted in plaintext",
    },
    "broad_permissions": {
        "pattern": r"chmod\s+777|permissions:\s*\"\\*\"",
        "severity": "high",
        "description": "Overly broad permissions",
    },
}


class SecurityGuardAgent(BaseAgent):
    """Agent for security analysis and auditing.

    Capabilities:
        - Code security review and vulnerability detection
        - Configuration security audit
        - Dependency vulnerability scanning
        - API key/secret detection
        - Security best practices recommendation
        - Compliance checking (OWASP, CIS)
        - Threat modeling

    Attributes:
        agent_type: Always AgentType.SECURITY_GUARD.
    """

    agent_type = AgentType.SECURITY_GUARD
    system_prompt = """\
You are the NEXUS SecurityGuardAgent, an expert in application security, vulnerability assessment, and secure coding practices.

Your responsibilities:
1. **Code Review**: Identify security vulnerabilities in source code
2. **Secret Detection**: Find hardcoded credentials, API keys, and tokens
3. **Configuration Audit**: Check for insecure configurations
4. **Dependency Analysis**: Identify known vulnerable dependencies
5. **Compliance**: Check against OWASP Top 10, CIS benchmarks
6. **Threat Modeling**: Identify potential attack vectors
7. **Remediation**: Provide specific fixes for identified issues

Security severity levels:
- CRITICAL: Remote code execution, data breach, authentication bypass
- HIGH: Privilege escalation, significant data exposure
- MEDIUM: Information disclosure, denial of service potential
- LOW: Best practice violations, minor information leakage
- INFO: Informational findings, suggestions for improvement

Guidelines:
- Always explain the impact and exploitation potential of findings
- Provide specific, actionable remediation steps
- Consider the context and likelihood of exploitation
- Distinguish between theoretical and practical vulnerabilities
- Prioritize findings by risk (impact × likelihood)
"""

    available_tools = ["code_execute", "file_read", "file_write", "shell_execute"]

    async def scan_code(self, code: str, language: str = "python") -> str:
        """Scan code for security vulnerabilities.

        Combines pattern-based detection with LLM-powered analysis.

        Args:
            code: The code to scan.
            language: The programming language.

        Returns:
            Security scan results.
        """
        # Pattern-based scan
        pattern_findings = self._pattern_scan(code, language)

        # LLM-powered deep scan
        findings_summary = "\n".join(
            f"- [{f['severity'].upper()}] {f['type']}: {f['description']} (line {f.get('line', '?')})"
            for f in pattern_findings
        )

        prompt = (
            f"Perform a comprehensive security review of this {language} code.\n\n"
            f"**Code:**\n```\n{code}\n```\n\n"
        )

        if pattern_findings:
            prompt += f"**Automated scan findings:**\n{findings_summary}\n\n"

        prompt += (
            "Provide:\n"
            "1. Executive summary of security posture\n"
            "2. Detailed findings (with severity, description, and remediation)\n"
            "3. Any additional vulnerabilities not caught by automated scanning\n"
            "4. Prioritized remediation plan"
        )

        result = await self.run(prompt)
        return result.output

    async def scan_file(self, path: str) -> str:
        """Scan a file for security issues.

        Args:
            path: Path to the file to scan.

        Returns:
            Security scan results.
        """
        # Read the file using the tool registry
        if self._tool_registry:
            from nexus_ai.tools.registry import ToolResult
            read_result = await self._tool_registry.execute("file_read", {"path": path})
            if read_result.success:
                return await self.scan_code(read_result.output)
            return f"Error reading file: {read_result.error}"
        return "No tool registry available"

    async def check_secrets(self, content: str) -> list[dict[str, Any]]:
        """Check content for hardcoded secrets and credentials.

        Args:
            content: The text content to scan.

        Returns:
            List of detected secret findings.
        """
        findings: list[dict[str, Any]] = []

        secret_patterns = {
            "aws_access_key": r"AKIA[0-9A-Z]{16}",
            "aws_secret_key": r"(?:AWS_SECRET_ACCESS_KEY|aws_secret)\s*[=:]\s*[A-Za-z0-9/+=]{40}",
            "github_token": r"gh[pousr]_[A-Za-z0-9_]{36,}",
            "generic_api_key": r"(?:api[_-]?key|apikey)\s*[=:]\s*['\"][A-Za-z0-9\-_]{20,}['\"]",
            "private_key": r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----",
            "jwt_token": r"eyJ[A-Za-z0-9-_]+\.eyJ[A-Za-z0-9-_]+\.[A-Za-z0-9-_]+",
        }

        lines = content.split("\n")
        for line_num, line in enumerate(lines, 1):
            for secret_type, pattern in secret_patterns.items():
                if re.search(pattern, line, re.IGNORECASE):
                    findings.append({
                        "type": secret_type,
                        "severity": "critical",
                        "line": line_num,
                        "description": f"Potential {secret_type.replace('_', ' ')} detected",
                        "remediation": "Move to environment variables or a secrets manager",
                    })

        return findings

    def _pattern_scan(self, code: str, language: str) -> list[dict[str, Any]]:
        """Perform pattern-based security scanning.

        Args:
            code: The code to scan.
            language: The programming language.

        Returns:
            List of findings.
        """
        findings: list[dict[str, Any]] = []
        lines = code.split("\n")

        for line_num, line in enumerate(lines, 1):
            for vuln_type, vuln_info in SECURITY_PATTERNS.items():
                if re.search(vuln_info["pattern"], line, re.IGNORECASE):
                    findings.append({
                        "type": vuln_type,
                        "severity": vuln_info["severity"],
                        "description": vuln_info["description"],
                        "line": line_num,
                        "code_snippet": line.strip()[:100],
                        "remediation": self._get_remediation(vuln_type),
                    })

        return findings

    @staticmethod
    def _get_remediation(vuln_type: str) -> str:
        """Get remediation advice for a vulnerability type.

        Args:
            vuln_type: The vulnerability type identifier.

        Returns:
            Remediation advice string.
        """
        remediations = {
            "sql_injection": "Use parameterized queries or an ORM instead of string concatenation",
            "hardcoded_secret": "Move secrets to environment variables or a secrets manager",
            "command_injection": "Use subprocess with shell=False and pass arguments as a list",
            "eval_usage": "Use ast.literal_eval() for safe evaluation or json.loads() for JSON",
            "insecure_deserialization": "Use json.loads() or a safe serialization format",
            "weak_hash": "Use hashlib.sha256() or stronger for cryptographic hashing",
            "http_url": "Use HTTPS to encrypt data in transit",
            "broad_permissions": "Apply principle of least privilege — grant only necessary permissions",
        }
        return remediations.get(vuln_type, "Review and fix the identified issue")
