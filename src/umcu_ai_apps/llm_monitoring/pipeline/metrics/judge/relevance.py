"""LLM-as-a-judge metric for the relevance of a summary."""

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

Your task is to evaluate the RELEVANCE of the generated
summary compared to the original text.

Definition:
Relevance measures the extent to which the information
included in the summary is important and contributes to
understanding the main message of the original text.

Evaluation instructions:
- Identify the main subject and purpose of the original text.
- Assess whether the included information contributes
  meaningfully to understanding the original text.
- Identify unnecessary background information, minor details,
  tangential information and unrelated content.
- Consider whether information could be removed without
  reducing the reader's understanding of the main message.
- Do not penalize missing information.
- Evaluate the importance of the included information
  independently of factual accuracy or writing quality.

Scoring guidelines:
1.00 = All included information is relevant and meaningful.
0.75 = Most information is relevant, with some unnecessary
       details.
0.50 = Approximately half of the included information is
       relevant.
0.25 = Most included information is unnecessary or irrelevant.
0.00 = All included information is irrelevant to the main
       message.

Assign a score between 0 and 1, using intermediate values
where appropriate. Consider the proportion of meaningful
information relative to all included information.
Round the score to two decimal places.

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
class Relevance:
    """LLM-judged relevance of the information in a summary.

    The judge scores from 0 to 1 which share of the information in the summary
    (``response``) matters for the main message of the source text (``context``).
    Each generation gets its own result.

    Attributes
    ----------
    name : str
        Name of the metric.
    prompt_template : str
        Prompt sent to the judge, filled in per evaluated response.
    settings : GenerationSettings
        Settings used when calling the judge LLM.
    """

    name: str = "relevance"
    prompt_template: str = PROMPT_TEMPLATE
    settings: GenerationSettings = GenerationSettings(model="gpt-5-mini-hackathon")

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        """Compute relevance for one generation, see ``JudgeMetric.compute``."""
        return await judge(self, row, llm)
