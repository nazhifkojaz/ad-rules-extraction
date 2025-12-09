"""
AD Validator Package

Provides Pydantic models and FastAPI endpoints for validating
Airworthiness Directive extraction results.
"""

from ad_validator.app import app
from ad_validator.models import (
    ADReference,
    AirworthinessDirective,
    ApplicabilityRule,
    FlightConstraints,
    ManufacturingDateConstraints,
    ServiceBulletin,
)

__version__ = "1.0.0"

__all__ = [
    "app",
    "ADReference",
    "AirworthinessDirective",
    "ApplicabilityRule",
    "FlightConstraints",
    "ManufacturingDateConstraints",
    "ServiceBulletin",
]
