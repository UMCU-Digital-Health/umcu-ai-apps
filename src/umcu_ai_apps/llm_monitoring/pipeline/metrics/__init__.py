"""Registry of all metrics the pipeline runs.

To add a metric, create a class in ``simple/`` or ``judge/`` and add an instance
to the matching list below.
"""

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.faithfulness import (
    Faithfulness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.medical_device import (
    MedicalDeviceCheck,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.relevance import Relevance
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    SimpleMetric,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.bleu import Bleu, SelfBleu
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.document import (
    Placeholders,
    ResponseLength,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.readability import (
    Readability,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.rouge import Rouge
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.sari import Sari
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.source import (
    Fragments,
    NovelNgrams,
    NovelNumbers,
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
    NovelNumbers(),
    Uniformity(),
    Readability(),
    ResponseLength(),
    Placeholders(),
]
JUDGE_METRICS: list[JudgeMetric] = [
    Completeness(),
    Faithfulness(),
    Relevance(),
    MedicalDeviceCheck(),
]
