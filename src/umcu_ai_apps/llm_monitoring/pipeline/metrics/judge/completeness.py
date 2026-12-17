"""LLM-as-a-judge metric for the completeness of a summary."""

from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.scoring import judge
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
    Row,
)

# Double braces are literal braces for str.format.
PROMPT_TEMPLATE = """\
You are an expert evaluator of automatically generated summaries.

Your task is to evaluate the COMPLETENESS of the generated
summary compared to the original text.

Definition:
Completeness measures the extent to which the summary captures
the essential information from the original text.

Evaluation instructions:
- Identify the main points and essential information in the
  original text.
- Determine whether these are adequately represented in the
  generated summary.
- Pay particular attention to important findings, events,
  decisions, outcomes, conclusions and qualifications.
- Identify omissions that affect the reader's understanding.
- Accept paraphrases that preserve the original meaning.
- Recognize that a summary does not need to include every detail.
- Do not penalize additional irrelevant information or
  writing quality.

Scoring guidelines:
1.00 = All essential information is adequately represented.
0.75 = Most essential information is represented, with minor
       omissions.
0.50 = Approximately half of the essential information is
       adequately represented.
0.25 = Only a limited proportion of essential information
       is represented.
0.00 = None of the essential information is represented.

Assign a score between 0 and 1, using intermediate values
where appropriate. Consider both the amount and importance
of omitted information. Round the score to two decimal places.

Original text:
{original_text}

Generated summary:
{generated_summary}

Return only valid JSON with a brief justification and a
numerical score.

{{
  "justification": "...",
  "score": 0.00
}}
"""


@dataclass(frozen=True)
class Completeness:
    """LLM-judged completeness of a summary with respect to its source text.

    The judge scores from 0 to 1 how much of the essential information of the
    source text (``context``) the summary (``response``) captures. Each generation
    gets its own result.

    Attributes
    ----------
    name : str
        Name of the metric.
    prompt_template : str
        Prompt sent to the judge, filled in per evaluated response.
    settings : GenerationSettings
        Settings used when calling the judge LLM.
    """

    name: str = "completeness"
    prompt_template: str = PROMPT_TEMPLATE
    settings: GenerationSettings = GenerationSettings(model="gpt-5-mini-hackathon")

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        """Compute completeness for one generation, see ``JudgeMetric.compute``."""
        return await judge(self, row, llm)
