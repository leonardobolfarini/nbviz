import logging
import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from time import perf_counter


logger = logging.getLogger("nbviz.performance")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    logger.addHandler(handler)
logger.propagate = False
_context = ContextVar("timing_context", default=None)


def identify_analysis(title=None, analysis_id=None):
    """Associate timings in the current request or worker task with an analysis."""
    context = dict(_context.get() or {})
    if title:
        context["titulo"] = str(title)
    if analysis_id is not None:
        context["analise"] = str(analysis_id)
    _context.set(context)


@contextmanager
def measure(operation, stage, **details):
    """Log elapsed wall time, including failed stages, without changing results."""
    start = perf_counter()
    outcome = {"status": "ok"}
    try:
        yield outcome
    except BaseException:
        outcome["status"] = "erro"
        raise
    finally:
        elapsed = perf_counter() - start
        combined = {**(_context.get() or {}), **details}
        fields = " ".join(
            f"{key}={json.dumps(value, ensure_ascii=False) if key == 'titulo' else value}"
            for key, value in combined.items()
        )
        logger.info(
            "[TEMPO] operacao=%s etapa=%s status=%s segundos=%.6f %s",
            operation, stage, outcome["status"], elapsed, fields,
        )


def timed(operation, analysis_id=False):
    def decorate(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            token = _context.set({})
            details = {}
            if analysis_id:
                details["analise"] = args[0] if args else kwargs.get("analysis_id")
            try:
                with measure(operation, "total", **details) as outcome:
                    result = func(*args, **kwargs)
                    status_code = result[1] if isinstance(result, tuple) and len(result) > 1 else getattr(result, "status_code", None)
                    if isinstance(status_code, int) and status_code >= 400:
                        outcome["status"] = "erro"
                    return result
            finally:
                _context.reset(token)
        return wrapper
    return decorate
