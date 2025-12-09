# AD Rules Extraction & Validation

A simple flow to for extracting, validating, and evaluating Airworthiness Directive (AD) data using n8n and FastAPI.

[![Tests](https://img.shields.io/badge/tests-72%20passed-brightgreen)](tests/)
[![Coverage](https://img.shields.io/badge/coverage-88%25-green)](htmlcov/index.html)
[![Python](https://img.shields.io/badge/python-3.12-blue)](https://www.python.org)

## Overview

This system provides a complete pipeline for processing Airworthiness Directives (ADs):

1. **PDF Text Extraction** - Extract text from AD PDF documents
2. **LLM-Powered Extraction** - Use LLMs to parse unstructured AD text into structured data
3. **Validation** - Validate extracted data with strict Pydantic schemas
4. **Storage** - Merge validated ADs into a centralized database
5. **Evaluation** - Determine aircraft applicability based on complex rule sets

The system integrates seamlessly with n8n workflows, and can be turned into automated pipelines for AD processing (see `n8n_workflow/n8n_howto.md` for details).

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/nazhifkojaz/ad-rules-extraction.git
cd ad-rules-extraction

# Install dependencies using uv
uv sync

# Install test dependencies (optional)
uv sync --extra test
```

### Run the API Server

```bash
# Using main.py
python main.py
```

The API will be available at `http://localhost:8000` (and the swagger docs at `http://localhost:8000/docs`).

### Quick Test

```bash
# Health check
curl http://localhost:8000/health
```

## Features

### Core Capabilities

- **PDF Text Extraction**: Extract text from AD PDF documents using PyPDF2
- **LLM Integration**: Validate LLM-extracted AD data with strict Pydantic schemas
- **Complex Rule Evaluation**: Evaluate aircraft applicability based on:
  - Aircraft models (with partial matching)
  - Manufacturing Serial Numbers (MSN)
  - Modifications (required and excluded)
  - Service Bulletins (with revision comparison)
  - Flight hours and cycles constraints
  - Manufacturing date ranges
- **n8n Integration**: REST API endpoints for seamless workflow automation
- **Comprehensive Testing**: 88% code coverage with 72 passing tests

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/` | GET | API information |
| `/validate` | POST | Validate AD data structure |
| `/convert_to_pdf` | POST | Extract text from PDF |
| `/merge` | POST | Merge AD to database |
| `/evaluate` | POST | Evaluate aircraft against AD |

## Usage

### API Endpoints

The API is designed for integration with n8n workflows, but can be used directly via HTTP requests.

#### 1. Extract Text from PDF

```bash
curl -X POST http://localhost:8000/convert_to_pdf \
  -F "file=@data/EASA_AD_2025-0254_1.pdf"
```

Response:
```json
{
  "success": true,
  "filename": "EASA_AD_2025-0254_1.pdf",
  "page_count": 5,
  "text": "Full extracted text from PDF..."
}
```

#### 2. Validate LLM-Extracted AD Data

```bash
curl -X POST http://localhost:8000/validate \
  -H "Content-Type: application/json" \
  -d @data/schema_example.json
```

Success response (200):
```json
{
  "valid": true,
  "message": "Validation successful",
  "data": {
    "ad_id": "FAA-AD-2024-15-22",
    "ad_number": "2024-15-22",
    "authority": "FAA",
    ...
  }
}
```

Validation error response (422):
```json
{
  "valid": false,
  "message": "Validation failed",
  "errors": [
    {
      "type": "missing",
      "loc": ["issue_date"],
      "msg": "Field required"
    }
  ]
}
```

#### 3. Merge Validated AD to Database

```bash
curl -X POST http://localhost:8000/merge \
  -H "Content-Type: application/json" \
  -d @data/schema_example.json
```

Use `?overwrite=true` to replace existing ADs with the same ID.

#### 4. Evaluate Aircraft Against AD

```bash
curl -X POST http://localhost:8000/evaluate \
  -H "Content-Type: application/json" \
  -d '{
    "aircraft_model": "A320-214",
    "msn": "5234",
    "modifications": [],
    "service_bulletins": [],
    "flight_hours": 1500,
    "ad_id": "EASA-AD-2025-0254"
  }'
```

Response:
```json
{
  "result": "Affected",
  "reason": "Aircraft matches all criteria for this AD",
  "ad_id": "EASA-AD-2025-0254",
  "ad_title": "Airworthiness Directives; Airbus S.A.S. A320 and A321...",
  "aircraft": {
    "model": "A320-214",
    "msn": "5234"
  }
}
```

**Possible Results:**
- `"Affected"` - Aircraft is affected by the AD
- `"Not affected"` - Aircraft matches model but is excluded (has mod/SB, outside constraints)
- `"Not applicable"` - Aircraft model is not covered by the AD

### CLI Tools

#### Single Aircraft Evaluation

```bash
python evaluate_cli.py \
  --model "A320-214" \
  --msn "5234" \
  --modifications "mod 24591" \
  --ad-id "EASA-AD-2025-0254"
```

#### Batch Evaluation from CSV

```bash
python evaluate_cli.py \
  --input data/test.csv \
  --output data/results.csv
```

This will:
- Read aircraft data from CSV
- Evaluate each aircraft against all ADs in the database
- Output results with columns for each AD

#### Dedicated Evaluation Script for the test data (data/test.csv)

```bash
python scripts/evaluate_test_data.py
```

Evaluates all aircraft in `data/test.csv` and outputs detailed results to `data/results.csv`.

### n8n Integration

For automated workflow integration, see `n8n_workflow/n8n_howto.md` for detailed setup instructions.

**n8n workflow highlight:**
1. **Upload PDF** → Extract text (`/convert_to_pdf`)
2. **Send to LLM** → Process with prompt from `n8n_workflow/llm_prompt.md`
3. **Validate** → Check LLM output (`/validate`)
4. **Merge** → Store in database (`/merge`)

## Testing

### Run Test Suite

```bash
# Run all tests
uv run pytest

# Run with verbose output
uv run pytest -v

# Run specific test file
uv run pytest tests/test_evaluator.py

# Run with coverage report
uv run pytest --cov=ad_validator --cov-report=html
```

## Project Structure

```
ad-rules-extraction/
├── ad_validator/              # Main package
│   ├── __init__.py           # Package initialization
│   ├── models.py             # Pydantic models for AD schema
│   ├── app.py                # FastAPI application and routes
│   └── evaluator.py          # Aircraft evaluation engine
├── tests/                     # Test suite
│   ├── conftest.py           # Shared pytest fixtures
│   ├── test_models.py        # Model validation tests
│   ├── test_evaluator.py     # Evaluation engine tests
│   └── test_api.py           # API endpoint tests
├── data/                      # Data files
│   ├── ad_rules.json         # AD database
│   ├── schema_example.json   # Example AD structure
│   ├── test.csv              # Test aircraft data
│   └── *.pdf                 # Sample AD PDFs
├── scripts/                   # Utility scripts
│   └── evaluate_test_data.py # Batch evaluation script
├── n8n_workflow/              # n8n workflow files
│   ├── n8n_howto.md          # n8n workflow setup guide
│   ├── llm_prompt.md         # LLM prompt for AD extraction
│   └── ad_extraction_workflow.json # n8n workflow template
├── main.py                    # API server entry point
├── evaluate_cli.py            # CLI evaluation tool
├── REAMDE.md                  # Project documentation
├── report.md                  # My thoughts and report on the project
├── pyproject.toml             # Project dependencies
└── pytest.ini                 # Test configuration
```

## Data Schema

### Airworthiness Directive Structure

```json
{
  "ad_number": "2024-15-22",  // This is the AD number without authority prefix
  "authority": "FAA", //  Issuing authority (e.g., FAA, EASA)
  "ad_id": "FAA-AD-2024-15-22",  // Auto-generated (authority + AD + AD number)
  "issue_date": "2024-08-10", // YYYY-MM-DD
  "effective_date": "2024-09-01", // YYYY-MM-DD
  "title": "Full AD title", // Full title of the AD
  "ata_chapter": "57", // ATA chapter number as string
  "raw_applicability_text": "Original applicability text from AD", // Raw text (for reference if ever needed to cross-check or review)
  "applicability_rules": [
    {
      "aircraft_models": ["A320-211", "A320-212"], // affected models
      "msn_constraints": ["5234", "6789"], // list of MSNs (if any)
      "required_modifications": ["12345"], // list of required modifications
      "excluded_if_modifications": ["24591"], // list of excluded modifications
      "required_service_bulletins": [], // list of required SBs
      "excluded_if_service_bulletins": [ // list of excluded SBs with revisions constraints
        {"sb_number": "A320-57-1089", "revision": "04"}
      ],
      "manufacturing_date_constraints": { // manufacturing date range constraint
        "start_date": "2020-01-01",
        "end_date": "2023-12-31"
      },
      "flight_hours_constraints": {"min": 1000, "max": null}, // flight hours range
      "flight_cycles_constraints": {"min": null, "max": 5000}, // flight cycles range
      "notes": "Additional applicability notes" // any extra notes
    }
  ],
  "supersedes": [
    {"ad_number": "2023-12-05", "authority": "FAA"} // list of superseded ADs
  ],
  "superseded_by": null, // AD that supersedes this one (if any)
  "remarks": "Additional remarks" // any extra remarks
}
```

### AD ID Construction

I found that LLM struggles to consistently format the `ad_id` field correctly despite the instruction, so to ensure consistency, I have implemented automatic construction of the `ad_id` field based on the `ad_number` and `authority` fields.

The system automatically constructs full AD IDs:

- **Input**: `ad_number` (e.g., "2024-15-22") + `authority` (e.g., "FAA")
- **Output**: `ad_id` as `{authority}-AD-{ad_number}` (e.g., "FAA-AD-2024-15-22")

Examples:
- FAA AD: `"2024-15-22"` + `"FAA"` → `"FAA-AD-2024-15-22"`
- EASA AD: `"2025-0254"` + `"EASA"` → `"EASA-AD-2025-0254"`
