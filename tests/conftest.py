"""
Shared pytest fixtures for all tests.
"""

import pytest
import json
import tempfile
from pathlib import Path
from datetime import date

from fastapi.testclient import TestClient
from ad_validator.app import app
from ad_validator.models import (
    AirworthinessDirective,
    ADReference,
    ApplicabilityRule,
    ServiceBulletin,
    FlightConstraints,
    ManufacturingDateConstraints,
)
from ad_validator.evaluator import AircraftInfo


@pytest.fixture
def client():
    """FastAPI test client."""
    return TestClient(app)


@pytest.fixture
def sample_ad():
    """Sample Airworthiness Directive for testing."""
    return AirworthinessDirective(
        ad_number="2024-15-22",
        authority="FAA",
        issue_date=date(2024, 8, 10),
        effective_date=date(2024, 9, 1),
        title="Test Airworthiness Directive",
        ata_chapter="57",
        raw_applicability_text="Test applicability text",
        applicability_rules=[
            ApplicabilityRule(
                aircraft_models=["A320-211", "A320-212"],
                msn_constraints=[],
                required_modifications=[],
                excluded_if_modifications=["24591"],
                required_service_bulletins=[],
                excluded_if_service_bulletins=[
                    ServiceBulletin(sb_number="A320-57-1089", revision="04")
                ],
                manufacturing_date_constraints=None,
                flight_hours_constraints=FlightConstraints(min=1000, max=None),
                flight_cycles_constraints=None,
                notes=None
            )
        ],
        supersedes=[
            ADReference(ad_number="2023-12-05", authority="FAA"),
            ADReference(ad_number="2022-18-33", authority="FAA")
        ],
        superseded_by=None,
        remarks=None
    )


@pytest.fixture
def sample_ad_dict(sample_ad):
    """Sample AD as dictionary."""
    return sample_ad.model_dump(mode="json")


@pytest.fixture
def sample_aircraft():
    """Sample aircraft for evaluation."""
    return AircraftInfo(
        aircraft_model="A320-211",
        msn="5234",
        modifications=[],
        service_bulletins=[],
        flight_hours=1500,
        flight_cycles=None,
        manufacturing_date=None
    )


@pytest.fixture
def sample_aircraft_with_mod():
    """Sample aircraft with excluded modification."""
    return AircraftInfo(
        aircraft_model="A320-211",
        msn="6789",
        modifications=["24591"],
        service_bulletins=[],
        flight_hours=1500,
        flight_cycles=None,
        manufacturing_date=None
    )


@pytest.fixture
def sample_aircraft_with_sb():
    """Sample aircraft with excluded service bulletin."""
    return AircraftInfo(
        aircraft_model="A320-211",
        msn="7456",
        modifications=[],
        service_bulletins=[{"sb_number": "A320-57-1089", "revision": "04"}],
        flight_hours=1500,
        flight_cycles=None,
        manufacturing_date=None
    )


@pytest.fixture
def temp_ad_rules_file():
    """Temporary AD rules file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        initial_data = {"ads": []}
        json.dump(initial_data, f)
        temp_path = Path(f.name)

    yield temp_path

    # Cleanup
    if temp_path.exists():
        temp_path.unlink()


@pytest.fixture
def sample_pdf_content():
    """Sample PDF text content."""
    return "Sample AD text content for testing PDF extraction."
