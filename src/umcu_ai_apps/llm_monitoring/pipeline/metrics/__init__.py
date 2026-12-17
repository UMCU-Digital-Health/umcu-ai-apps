"""Registry of all metrics the pipeline runs.

To add a simple metric, create a class in ``simple/`` and add an instance below. To
add a judge metric, add a ``JudgeMetric`` with its prompt to ``judges.py``.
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
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.bleu import Bleu, SelfBleu
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.readability import (
    Readability,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.rouge import Rouge
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.sari import Sari
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.source import (
    Fragments,
    NovelNgrams,
    Uniformity,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.translation import Chrf

SIMPLE_METRICS: list[SimpleMetric] = [
    Bleu(),
    SelfBleu(),
    Chrf(),
    Rouge(),
    Sari(),
    Fragments(),
    NovelNgrams(),
    Uniformity(),
    Readability(),
]
JUDGE_METRICS: list[JudgeMetric] = [
    COMPLETENESS,
    FAITHFULNESS,
    RELEVANCE,
    MEDICAL_DEVICE_CHECK,
]
