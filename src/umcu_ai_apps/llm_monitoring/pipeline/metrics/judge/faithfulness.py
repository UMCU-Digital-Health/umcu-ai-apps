"""LLM-as-a-judge metric for the faithfulness of a summary."""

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

Your task is to evaluate the FAITHFULNESS of the generated
summary compared to the original text.

Definition:
Faithfulness measures the extent to which the information
presented in the summary is factually consistent with and
supported by the original text.

Evaluation instructions:
- Check whether all statements are supported by the original text.
- Identify fabricated information, factual inaccuracies,
  contradictions and misinterpretations.
- Pay particular attention to numerical values, names, dates,
  negations, causal relationships and uncertainty.
- Accept paraphrases that preserve the original meaning.
- Do not use external knowledge.
- Do not penalize omissions, irrelevant information or
  writing quality.

Scoring guidelines:
1.00 = All information is factually accurate and supported.
0.75 = Mostly accurate, with minor factual inaccuracies.
0.50 = Partially accurate, with several factual inaccuracies
       or unsupported statements.
0.25 = Substantial factual inaccuracies or misrepresentations.
0.00 = Entirely inaccurate, unsupported or contradictory.

Assign a score between 0 and 1, using intermediate values
where appropriate. Consider both the frequency and severity
of factual errors. Round the score to two decimal places.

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
class Faithfulness:
    """LLM-judged faithfulness of a summary with respect to its source text.

    The judge scores from 0 to 1 how far the information in the summary
    (``response``) is supported by and consistent with the source text
    (``context``). Each generation gets its own result.

    Attributes
    ----------
    name : str
        Name of the metric.
    prompt_template : str
        Prompt sent to the judge, filled in per evaluated response.
    settings : GenerationSettings
        Settings used when calling the judge LLM.
    """

    name: str = "faithfulness"
    prompt_template: str = PROMPT_TEMPLATE
    settings: GenerationSettings = GenerationSettings(model="gpt-5-mini-hackathon")

    async def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        """Compute faithfulness for one generation, see ``JudgeMetric.compute``."""
        return await judge(self, row, llm)
