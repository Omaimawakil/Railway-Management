import json
from pathlib import Path
from typing import List

from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OrdinalEncoder


def read_jsonl(path: Path) -> List[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def make_pipeline(num_cols: List[str], cat_cols: List[str], estimator) -> Pipeline:
    """Preprocessing is saved INSIDE the model, so inference can never differ from training.
    Unseen categories -> -1, missing numbers stay NaN (the boosting model handles NaN)."""
    pre = ColumnTransformer(
        [("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                                encoded_missing_value=-1), cat_cols),
         ("num", "passthrough", num_cols)],
        verbose_feature_names_out=False,
    )
    return Pipeline([("pre", pre), ("model", estimator)])
