"""LLM-as-a-judge metric for the completeness of a response."""

import json
import logging
from dataclasses import dataclass

from umcu_ai_apps.llm_monitoring.pipeline.data import REQUIRED_COLUMNS, ExportData
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    LLMClient,
    MetricResult,
)

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a meticulous clinical reviewer who evaluates AI-generated discharge "
    "letters against the patient record. You answer only with valid JSON."
)

# Double braces are literal braces for str.format.
PROMPT_TEMPLATE = """\
Below are a patient record (the source of truth) and a discharge letter that was \
generated from it. The texts are in Dutch.

Evaluate how complete the discharge letter is:
1. List every clinically important fact from the patient record that belongs in a \
discharge letter: reason for admission, diagnoses, procedures, complications, \
relevant test results, consultations, medication changes (including antibiotics and \
anticoagulation), and follow-up or discharge arrangements. Ignore trivial details \
such as daily vital signs, meals, visitors or room changes.
2. For each fact, decide whether the discharge letter mentions it correctly. A fact \
that is omitted, or that the letter contradicts, is not present.

Patient record:
<record>
{context}
</record>

Discharge letter:
<letter>
{response}
</letter>

Answer with JSON only, in this format:
{{"facts": [{{"fact": "<short description in English>", "present": true}}]}}
"""


def parse_judge_answer(answer: str) -> float | None:
    """Turn the judge's answer into the fraction of facts that are present.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain the JSON from
        ``PROMPT_TEMPLATE``.

    Returns
    -------
    float | None
        Fraction of facts present in the response, or None if the answer cannot be
        parsed or lists no facts.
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
    """LLM-judged completeness of the response with respect to the context.

    The judge lists the clinically important facts in the context and checks which
    of them the response contains. Each row gets its own result: the fraction of
    facts present in its response.

    Each row of the export data must contain the ``REQUIRED_COLUMNS``: ``context``
    (the source text), ``response`` (the generated text) and ``generation_id``.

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
