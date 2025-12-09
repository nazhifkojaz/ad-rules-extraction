import io
import json
from pathlib import Path
from typing import Optional, List
from datetime import date

from fastapi import FastAPI, HTTPException, UploadFile, File, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError, BaseModel
from PyPDF2 import PdfReader

from ad_validator.models import AirworthinessDirective
from ad_validator.evaluator import (
    AircraftInfo,
    evaluate_aircraft_against_ad,
    parse_modifications_field
)


# Request models for API endpoints
class EvaluateRequest(BaseModel):
    """Request model for aircraft evaluation."""
    aircraft_model: str
    msn: Optional[str] = None
    modifications: Optional[List[str]] = None
    service_bulletins: Optional[List[dict]] = None
    flight_hours: Optional[int] = None
    flight_cycles: Optional[int] = None
    manufacturing_date: Optional[date] = None
    ad_id: str


app = FastAPI(
    title="AD Validator API",
    description="API for validating Airworthiness Directive extraction results",
    version="1.0.0"
)

# Configure CORS for n8n integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure this based on your n8n setup
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "ad-validator"}


@app.post("/validate")
async def validate_ad(data: dict):
    """
    Validate Airworthiness Directive data against the schema.

    Args:
        data: Dictionary containing AD data to validate

    Returns:
        JSON response with validated data or validation errors
    """
    try:
        # Validate the incoming data
        validated_ad = AirworthinessDirective(**data)

        return JSONResponse(
            status_code=200,
            content={
                "valid": True,
                "message": "Validation successful",
                "data": validated_ad.model_dump(mode="json")
            }
        )

    except ValidationError as e:
        # Return detailed validation errors
        return JSONResponse(
            status_code=422,
            content={
                "valid": False,
                "message": "Validation failed",
                "errors": e.errors()
            }
        )

    except Exception as e:
        # Handle unexpected errors
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected error during validation: {str(e)}"
        )


@app.post("/convert_to_pdf")
async def convert_to_pdf(file: UploadFile = File(...)):
    """
    Extract text from uploaded PDF file.

    Args:
        file: PDF file to extract text from

    Returns:
        JSON response with extracted text and metadata
    """
    if not file.filename.endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported"
        )

    try:
        # Read PDF content
        pdf_content = await file.read()
        reader = PdfReader(io.BytesIO(pdf_content))

        # Extract text from all pages
        text_parts = []
        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            text_parts.append(text)

        full_text = "\n\n".join(text_parts)

        return {
            "success": True,
            "filename": file.filename,
            "page_count": len(reader.pages),
            "text": full_text
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to extract text from PDF: {str(e)}"
        )


@app.post("/merge")
async def merge_ad(
    ad_data: AirworthinessDirective,
    overwrite: bool = Query(False, description="Overwrite if AD ID already exists")
):
    """
    Merge validated AD data into the ad_rules.json file.

    Args:
        ad_data: Validated Airworthiness Directive data
        overwrite: Whether to overwrite existing AD with same ID

    Returns:
        JSON response with merge status
    """
    data_file = Path(__file__).parent.parent / "data" / "ad_rules.json"

    try:
        # Read existing data
        if data_file.exists():
            with open(data_file, 'r') as f:
                existing_data = json.load(f)
        else:
            existing_data = {"ads": []}

        # Check for duplicates
        existing_ids = [ad.get("ad_id") for ad in existing_data.get("ads", [])]
        ad_id = ad_data.ad_id

        if ad_id in existing_ids:
            if not overwrite:
                raise HTTPException(
                    status_code=409,
                    detail=f"AD ID '{ad_id}' already exists. Use ?overwrite=true to replace it."
                )
            else:
                # Remove existing entry
                existing_data["ads"] = [
                    ad for ad in existing_data["ads"]
                    if ad.get("ad_id") != ad_id
                ]

        # Add new AD
        existing_data["ads"].append(ad_data.model_dump(mode="json"))

        # Write back to file
        data_file.parent.mkdir(parents=True, exist_ok=True)
        with open(data_file, 'w') as f:
            json.dump(existing_data, f, indent=4)

        return {
            "success": True,
            "message": f"AD {ad_id} merged successfully",
            "total_ads": len(existing_data["ads"]),
            "overwritten": ad_id in existing_ids
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to merge AD data: {str(e)}"
        )


@app.post("/evaluate")
async def evaluate_aircraft(request: EvaluateRequest):
    """
    Evaluate if an aircraft is affected by a specific AD.

    Args:
        request: Aircraft information and AD ID

    Returns:
        JSON response with evaluation result
    """
    data_file = Path(__file__).parent.parent / "data" / "ad_rules.json"

    try:
        # Load AD rules
        if not data_file.exists():
            raise HTTPException(
                status_code=404,
                detail="AD rules file not found. Please add ADs using the /merge endpoint first."
            )

        with open(data_file, 'r') as f:
            ad_data = json.load(f)

        # Find the requested AD
        target_ad = None
        for ad_dict in ad_data.get("ads", []):
            if ad_dict.get("ad_id") == request.ad_id:
                target_ad = AirworthinessDirective(**ad_dict)
                break

        if not target_ad:
            raise HTTPException(
                status_code=404,
                detail=f"AD '{request.ad_id}' not found in database"
            )

        # Create aircraft info object
        aircraft = AircraftInfo(
            aircraft_model=request.aircraft_model,
            msn=request.msn,
            modifications=request.modifications or [],
            service_bulletins=request.service_bulletins or [],
            flight_hours=request.flight_hours,
            flight_cycles=request.flight_cycles,
            manufacturing_date=request.manufacturing_date
        )

        # Evaluate
        result = evaluate_aircraft_against_ad(aircraft, target_ad)

        return {
            "result": result.result,
            "reason": result.reason,
            "ad_id": request.ad_id,
            "ad_title": target_ad.title,
            "aircraft": {
                "model": request.aircraft_model,
                "msn": request.msn
            }
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to evaluate aircraft: {str(e)}"
        )


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "service": "AD Validator API",
        "version": "1.0.0",
        "endpoints": {
            "health": "/health",
            "validate": "/validate (POST)",
            "convert_to_pdf": "/convert_to_pdf (POST)",
            "merge": "/merge (POST)",
            "evaluate": "/evaluate (POST)",
            "docs": "/docs"
        }
    }
