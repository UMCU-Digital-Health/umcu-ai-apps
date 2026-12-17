"""Registry of all metrics the pipeline runs.

To add a metric, create a class in ``simple/`` or ``judge/`` and add an instance
to the matching list below.
"""

from umcu_ai_apps.llm_monitoring.pipeline.metrics.judge.completeness import (
    Completeness,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.protocols import (
    JudgeMetric,
    SimpleMetric,
)
from umcu_ai_apps.llm_monitoring.pipeline.metrics.simple.rouge import Rouge

SIMPLE_METRICS: list[SimpleMetric] = [Rouge()]
JUDGE_METRICS: list[JudgeMetric] = [Completeness()]
