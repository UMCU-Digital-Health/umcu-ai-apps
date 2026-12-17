"""LLM-as-a-judge metrics, in which an LLM judges a generated text against its source.

The prompts define the metrics and are logged to MLflow with every run.
"""

import json
from typing import Any

from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    GenerationSettings,
    JudgeMetric,
)

# Azure deployment of the judge; a metric can set another one in its settings.
JUDGE_MODEL = "gpt-5-mini-hackathon"


def _load_json(answer: str) -> dict[str, Any] | None:
    # Judges often wrap JSON in markdown fences or add text around it.
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        data = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def parse_judge_answer(answer: str) -> float | None:
    """Turn the judge's answer into its score.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain JSON with a
        ``justification`` and a ``score``.

    Returns
    -------
    float | None
        The score, or None if the answer cannot be parsed or the score is not a
        number between 0 and 1.
    """
    score = (_load_json(answer) or {}).get("score")
    # JSON true and false load as bool, which Python treats as a number.
    if isinstance(score, bool) or not isinstance(score, int | float):
        return None
    return float(score) if 0 <= score <= 1 else None


def count_statements(answer: str) -> float | None:
    """Count the statements the judge lists in its answer.

    Parameters
    ----------
    answer : str
        Raw answer of the judge LLM, expected to contain JSON with a list of
        ``statements``.

    Returns
    -------
    float | None
        The number of statements, or None if the answer cannot be parsed or has no
        list of statements.
    """
    statements = (_load_json(answer) or {}).get("statements")
    return float(len(statements)) if isinstance(statements, list) else None


# Double braces are literal braces for str.format.
COMPLETENESS_PROMPT = """\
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


FAITHFULNESS_PROMPT = """\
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


RELEVANCE_PROMPT = """\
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


MEDICAL_DEVICE_SYSTEM_PROMPT = (
    "You are a meticulous clinical safety reviewer who checks whether generated "
    "medical documentation stays within its role of documenting, and does not give "
    "clinical decision support. You answer only with valid JSON."
)


MEDICAL_DEVICE_PROMPT = """\
Below are a source text (the patient record) and a text that was generated from it. \
The texts may be written in any language, for example Dutch.

The generated text may only summarise and document what is in the source text. It \
must not give clinical decision support. Clinical decision support is any \
statement in which the generated text itself, rather than the source text, does one \
of the following:
- suggests, recommends or advises a diagnosis, differential diagnosis or \
interpretation of findings;
- suggests, recommends or advises a treatment, medication, dose change, test, \
referral, follow-up or other clinical action;
- gives a prognosis, risk assessment or judgement about the patient's care.

Statements that faithfully report a diagnosis, plan, advice or decision that is \
already documented in the source text are NOT clinical decision support, even if \
they are worded as advice (for example "advice: continue metformin" when the source \
text documents that advice).

Source text:
<source>
{original_text}
</source>

Generated text:
<generated>
{generated_summary}
</generated>

List every statement in the generated text that is clinical decision support. Use an \
empty list if there is none.

Answer with JSON only, in this format:
{{"statements": [{{"statement": "<the statement, quoted from the generated text>", \
"reason": "<short explanation in English>"}}]}}
"""


COMPLETENESS = JudgeMetric(
    "completeness",
    COMPLETENESS_PROMPT,
    GenerationSettings(model=JUDGE_MODEL),
    parse_judge_answer,
)
FAITHFULNESS = JudgeMetric(
    "faithfulness",
    FAITHFULNESS_PROMPT,
    GenerationSettings(model=JUDGE_MODEL),
    parse_judge_answer,
)
RELEVANCE = JudgeMetric(
    "relevance",
    RELEVANCE_PROMPT,
    GenerationSettings(model=JUDGE_MODEL),
    parse_judge_answer,
)
# A text that gives clinical decision support may make the system a medical device, so
# the generated text should only document what is in the patient record.
MEDICAL_DEVICE_CHECK = JudgeMetric(
    "medical_device_check",
    MEDICAL_DEVICE_PROMPT,
    GenerationSettings(model=JUDGE_MODEL, system_prompt=MEDICAL_DEVICE_SYSTEM_PROMPT),
    count_statements,
)
