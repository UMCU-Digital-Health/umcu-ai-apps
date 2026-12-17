"""Registry of all metrics the pipeline runs.

To add a simple metric, write a function in ``reference.py``, ``source.py`` or
``response.py`` and register it below. To add a judge metric, add a ``JudgeMetric``
with its prompt to ``judges.py``.
"""

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judges import (
    COMPLETENESS,
    FAITHFULNESS,
    MEDICAL_DEVICE_CHECK,
    RELEVANCE,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    SimpleMetric,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.reference import bleu, chrf, rouge
from umcu_ai_apps.llm_monitoring.pipeline.metrics.response import (
    readability,
    self_bleu,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.sari import sari
from umcu_ai_apps.llm_monitoring.pipeline.metrics.source import (
    fragments,
    novel_ngrams,
    uniformity,
)

SIMPLE_METRICS: list[SimpleMetric] = [
    SimpleMetric("bleu", bleu),
    SimpleMetric("self_bleu", self_bleu),
    SimpleMetric("chrf", chrf),
    SimpleMetric("rouge", rouge),
    SimpleMetric("sari", sari),
    SimpleMetric("fragments", fragments),
    SimpleMetric("novel_ngrams", novel_ngrams),
    SimpleMetric("uniformity", uniformity),
    SimpleMetric("readability", readability),
]
JUDGE_METRICS: list[JudgeMetric] = [
    COMPLETENESS,
    FAITHFULNESS,
    RELEVANCE,
    MEDICAL_DEVICE_CHECK,
]
