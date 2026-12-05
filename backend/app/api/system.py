from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.analysis.embeddings import model_manager
from app.analysis.extraction import CODE_EXTENSIONS, DOCUMENT_EXTENSIONS
from app.analysis.language import LANGUAGES, MODEL_LANGUAGE_SUPPORT
from app.api.deps import get_current_user, is_staff
from app.core.config import get_settings
from app.database.session import get_db
from app.models import User
from app.services import stats

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected", "engine": model_manager.status()}


@router.get("/system/capabilities")
def capabilities(user: User = Depends(get_current_user)):
    settings = get_settings()
    engine = model_manager.status()
    return {
        "languages": [
            {"code": code, **meta, "model_support": MODEL_LANGUAGE_SUPPORT[code]} for code, meta in LANGUAGES.items()
        ],
        "document_extensions": sorted(DOCUMENT_EXTENSIONS),
        "code_extensions": CODE_EXTENSIONS,
        "max_upload_mb": settings.max_upload_mb,
        "max_files_per_upload": settings.max_files_per_upload,
        "engine": engine,
        "configured_model": settings.model_name,
        "llm_enabled": settings.llm_enabled,
    }


@router.get("/dashboard")
def dashboard(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    data = stats.dashboard(db, None if is_staff(user) else user.id)
    data["scope"] = "institution" if is_staff(user) else "personal"
    return data
