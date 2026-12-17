"""LLM-as-a-judge metric for the completeness of a summary."""

import json
from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import CONTEXT_COLUMN, RESPONSE_COLUMN
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
    Row,
)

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
    of them the summary (``response``) conveys. Each generation gets its own result:
    the fraction of key points present in its summary.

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
        model="gpt-5-mini-hackathon", system_prompt=SYSTEM_PROMPT
    )

    def compute(self, row: Row, llm: LLMClient) -> list[MetricResult]:
        """Compute completeness for one generation, see ``JudgeMetric.compute``."""
        prompt = self.prompt_template.format(
            context=row[CONTEXT_COLUMN], response=row[RESPONSE_COLUMN]
        )
        score = parse_judge_answer(llm.complete(prompt, self.settings))
        # The answer itself is not in the message, as it may contain patient data.
        if score is None:
            raise ValueError("Could not parse the completeness judgement.")
        return [MetricResult(self.name, "llm_judge", score)]
