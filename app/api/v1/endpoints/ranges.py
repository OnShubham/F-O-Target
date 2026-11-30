from zipfile import BadZipFile

from fastapi import APIRouter, HTTPException, Query, Response
from openpyxl.utils.exceptions import InvalidFileException

from app.core.config import get_settings
from app.services.workbook_reader import read_ranges


router = APIRouter()


@router.get("/ranges")
def list_ranges(
    response: Response,
    tolerance_percent: float | None = Query(default=None, ge=0, le=10),
) -> dict:
    response.headers["Cache-Control"] = "no-store"
    try:
        settings = get_settings()
        return read_ranges(
            tolerance_percent if tolerance_percent is not None else settings.tolerance_percent,
            settings.workbook_path,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Excel workbook was not found.") from exc
    except (OSError, BadZipFile, InvalidFileException) as exc:
        raise HTTPException(status_code=503, detail="Excel workbook could not be read.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
