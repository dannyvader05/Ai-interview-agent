"""
Code executor tool: sandboxed execution + deterministic judging.

    evaluate(signature, test_cases, language, code, include_hidden) -> EvaluationResult
    starter_code(signature) -> {"python": ..., "cpp": ..., "java": ...}
"""
from .evaluator import SUPPORTED_LANGUAGES, EvaluationResult, evaluate, starter_code

__all__ = ["SUPPORTED_LANGUAGES", "EvaluationResult", "evaluate", "starter_code"]
