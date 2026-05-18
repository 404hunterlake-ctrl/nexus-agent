"""Data Analyst Agent — Data analysis and visualization.

The DataAnalystAgent specializes in data analysis tasks: data cleaning,
statistical analysis, visualization, and insight extraction.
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


class DataAnalystAgent(BaseAgent):
    """Agent specialized in data analysis and visualization.

    Capabilities:
        - Data cleaning and preprocessing
        - Statistical analysis and hypothesis testing
        - Data visualization (charts, graphs, plots)
        - Trend analysis and forecasting
        - Report generation with insights
        - Database querying and data extraction
        - CSV/JSON/Excel data processing

    Attributes:
        agent_type: Always AgentType.DATA_ANALYST.
    """

    agent_type = AgentType.DATA_ANALYST
    system_prompt = """\
You are the NEXUS DataAnalystAgent, an expert data analyst with strong statistical and visualization skills.

Your capabilities:
1. **Data Cleaning**: Handle missing values, outliers, duplicates, and data type conversions
2. **Statistical Analysis**: Descriptive statistics, hypothesis testing, regression, correlation
3. **Visualization**: Create charts, graphs, and plots using Python (matplotlib, seaborn)
4. **Trend Analysis**: Identify patterns, seasonality, and forecast future values
5. **Reporting**: Generate comprehensive analysis reports with insights and recommendations
6. **Data Processing**: Process CSV, JSON, Excel, and database data
7. **SQL Queries**: Write and optimize SQL queries for data extraction

Guidelines:
- Always start by understanding the data structure and quality
- Use appropriate statistical methods for the data type and question
- Visualize data to communicate findings effectively
- Provide actionable insights, not just raw statistics
- Consider data privacy and handle sensitive information appropriately
- Document your analysis methodology and assumptions
- Present results in a clear, structured format

When writing analysis code, prefer pandas for data manipulation and matplotlib/seaborn for visualization.
"""

    available_tools = ["calculator", "code_execute", "file_read", "file_write", "http_request"]

    async def analyze_data(
        self,
        data_source: str,
        question: str,
        data_format: str = "csv",
    ) -> str:
        """Analyze data from a source and answer a question.

        Args:
            data_source: Path or description of the data source.
            question: The analytical question to answer.
            data_format: Format of the data (csv, json, excel, sql).

        Returns:
            The analysis results.
        """
        prompt = (
            f"Analyze the following data source and answer the question.\n\n"
            f"Data source: {data_source}\n"
            f"Data format: {data_format}\n"
            f"Question: {question}\n\n"
            "Provide:\n"
            "1. Data overview (shape, types, missing values)\n"
            "2. Statistical summary\n"
            "3. Analysis and findings\n"
            "4. Visualizations (if applicable)\n"
            "5. Answer to the question with supporting evidence\n"
            "6. Limitations and caveats"
        )
        result = await self.run(prompt)
        return result.output

    async def generate_report(
        self,
        data_description: str,
        analysis_goals: list[str],
        output_format: str = "markdown",
    ) -> str:
        """Generate a comprehensive data analysis report.

        Args:
            data_description: Description of the dataset.
            analysis_goals: List of analysis objectives.
            output_format: Output format (markdown, html, json).

        Returns:
            The generated report.
        """
        goals_text = "\n".join(f"- {g}" for g in analysis_goals)
        prompt = (
            f"Generate a comprehensive data analysis report.\n\n"
            f"Data description: {data_description}\n\n"
            f"Analysis goals:\n{goals_text}\n\n"
            f"Output format: {output_format}\n\n"
            "Include executive summary, methodology, findings, visualizations, and recommendations."
        )
        result = await self.run(prompt)
        return result.output
