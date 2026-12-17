"""LLM-as-a-judge metric for the completeness of a summary."""

import json
import logging
from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
)

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["context", "response", "generation_id"]

SYSTEM_PROMPT = (
    "You are a meticulous reviewer who evaluates summaries against the source text "
    "they were generated from. You answer only with valid JSON."
)

# Double braces are literal braces for str.format.
PROMPT_TEMPLATE = """\
Below are a source text (the source of truth) and a summary that was generated from \
it. The texts may be written in any language, for example Dutch.

Evaluate how complete the summary is:
1. List the key points of the source text: the information a reader of the summary \
needs, such as the main facts, findings, decisions, outcomes and follow-up actions. \
Ignore minor details, repetitions and background that a good summary would \
reasonably leave out.
2. For each key point, decide whether the summary conveys it correctly. Paraphrasing \
is fine. A key point that is omitted, or that the summary contradicts, is not \
present.

Source text:
<source>
{context}
</source>

Summary:
<summary>
{response}
</summary>

Answer with JSON only, in this format:
{{"facts": [{{"fact": "<short description of the key point in English>", \
"present": true}}]}}
"""


def parse_judge_answer(answer: str) -> float | None:
    """Turn the judge's answer into the fraction of key points that are present.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain the JSON from
        ``PROMPT_TEMPLATE``.

    Returns
    -------
    float | None
        Fraction of key points present in the summary, or None if the answer cannot be
        parsed or lists no key points.
    """
    # Judges often wrap JSON in markdown fences or add text around it.
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        facts = json.loads(answer[start : end + 1])["facts"]
        present = [fact["present"] for fact in facts]
    except (json.JSONDecodeError, KeyError, TypeError):
        return None
    if not present or not all(isinstance(p, bool) for p in present):
        return None
    return sum(present) / len(present)


@dataclass(frozen=True)
class Completeness:
    """LLM-judged completeness of a summary with respect to its source text.

    The judge lists the key points of the source text (``context``) and checks which
    of them the summary (``response``) conveys. Each row gets its own result: the
    fraction of key points present in its summary.

    Each row of the export data must contain the ``REQUIRED_COLUMNS``: ``context``
    (the source text), ``response`` (the generated summary) and ``generation_id``.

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
    settings: GenerationSettings = GenerationSettings(
        model="TODO", system_prompt=SYSTEM_PROMPT
    )

    def compute(self, data: ExportData, llm: LLMClient) -> list[MetricResult]:
        """Compute completeness, see ``JudgeMetric.compute``.

        Raises
        ------
        ValueError
            If a row misses one of the ``REQUIRED_COLUMNS``.
        """
        for row in data:
            missing = [column for column in REQUIRED_COLUMNS if column not in row]
            if missing:
                raise ValueError(f"Export row is missing required columns: {missing}")

        results: list[MetricResult] = []
        for row in data:
            prompt = self.prompt_template.format(
                context=row["context"], response=row["response"]
            )
            score = parse_judge_answer(llm.complete(prompt, self.settings))
            # Skip only this response, so one bad judge answer does not lose the run.
            if score is None:
                logger.warning(
                    f"Could not parse completeness judgement for generation "
                    f"{row['generation_id']}, skipping it."
                )
                continue
            results.append(
                MetricResult(
                    metric_name=self.name,
                    metric_type="llm_judge",
                    value=score,
                    generation_id=row["generation_id"],
                )
            )
        return results
