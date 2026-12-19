"""Loads saved models once and keeps them in memory (no retraining at startup)."""
import threading

import joblib

from module2.config import settings as S

_cache: dict = {}
_lock = threading.Lock()


class ModelNotTrainedError(RuntimeError):
    pass


def load(name: str) -> dict:
    with _lock:
        path = S.MODELS_DIR / f"{name}.joblib"
        if not path.exists():
            _cache.pop(name, None)
            raise ModelNotTrainedError(
                f"Model file {path.name} not found. Train first: python -m module2.training.train_all")
        if name not in _cache:
            _cache[name] = joblib.load(path)
        return _cache[name]


def clear() -> None:
    with _lock:
        _cache.clear()
