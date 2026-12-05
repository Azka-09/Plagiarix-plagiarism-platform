"""Runtime-tunable analysis settings: environment defaults overridden by admin-saved values."""

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import SystemSetting

TUNABLE = ("semantic_threshold", "lexical_threshold", "code_threshold", "retrieval_top_k", "max_followup_rounds")


def get_runtime_settings(db: Session) -> dict:
    settings = get_settings()
    values = {key: getattr(settings, key) for key in TUNABLE}
    for row in db.query(SystemSetting).filter(SystemSetting.key.in_(TUNABLE)):
        values[row.key] = row.value
    return values


def save_runtime_settings(db: Session, values: dict, user_id: int) -> dict:
    for key in TUNABLE:
        row = db.get(SystemSetting, key)
        if row is None:
            db.add(SystemSetting(key=key, value=values[key], updated_by=user_id))
        else:
            row.value, row.updated_by = values[key], user_id
    db.commit()
    return get_runtime_settings(db)
