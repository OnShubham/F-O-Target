from zipfile import BadZipFile

from fastapi import APIRouter, HTTPException, Response
from openpyxl.utils.exceptions import InvalidFileException

from app.services.workbook_reader import read_ranges


router = APIRouter()


@router.get("/ranges")
def list_ranges(response: Response) -> dict:
    response.headers["Cache-Control"] = "no-store"
    try:
        return read_ranges()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="Excel workbook was not found.") from exc
    except (OSError, BadZipFile, InvalidFileException) as exc:
        raise HTTPException(status_code=503, detail="Excel workbook could not be read.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
