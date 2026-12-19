"""Module 2 rule engine. Hard rules live here; ML and the optimiser can never override them."""
from module2.rules.compatibility import (  # noqa: F401
    BundleCheck,
    PairCheck,
    RuleResult,
    can_add,
    check_bundle,
    check_pair,
    filter_rules,
    load_rules_jsonl,
)
from module2.rules.dependencies import (  # noqa: F401
    Edge,
    OrderResult,
    SequenceCheck,
    check_sequence,
    dependency_edges,
    order_bundle,
)
from module2.rules.blocktype import (  # noqa: F401
    check_block_type,
    required_block_type,
)
from module2.rules.resources import (  # noqa: F401
    DeferredRecord,
    ResourceBundleCheck,
    check_crew_pool,
    check_task_resources,
    list_shortages,
    partition_by_resources,
)
from module2.rules.corridor import (  # noqa: F401
    DEFAULT_MIN_SEPARATION_MIN,
    check_corridor_schedule,
    check_window,
    windows_overlap,
)
from module2.rules.engine import (  # noqa: F401
    ALL_RULES_PASSED,
    DEFAULT_MAX_TASKS_PER_BLOCK,
    EMPTY_BUNDLE,
    MAX_TASKS_EXCEEDED,
    ValidationReport,
    filter_ready_tasks,
    validate_block,
    validate_bundle,
)