from datetime import date
from typing import Optional
from pydantic import BaseModel, Field, computed_field


class ServiceBulletin(BaseModel):
    """Service Bulletin reference with number and revision."""
    sb_number: str
    revision: str


class ADReference(BaseModel):
    """Reference to another Airworthiness Directive."""
    ad_number: str
    authority: str

    @computed_field
    @property
    def ad_id(self) -> str:
        """
        Construct full AD ID from authority and ad_number.
        Format: {authority}-AD-{ad_number}
        """
        return f"{self.authority}-AD-{self.ad_number}"


class FlightConstraints(BaseModel):
    """Flight hours or cycles constraints with min/max bounds."""
    min: Optional[int] = None
    max: Optional[int] = None


class ManufacturingDateConstraints(BaseModel):
    """Manufacturing date range constraints."""
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class ApplicabilityRule(BaseModel):
    """
    Rule defining when an AD applies to specific aircraft.
    Can include multiple constraint types.
    """
    aircraft_models: list[str] = Field(default_factory=list)
    msn_constraints: list[str] = Field(default_factory=list)
    required_modifications: list[str] = Field(default_factory=list)
    excluded_if_modifications: list[str] = Field(default_factory=list)
    required_service_bulletins: list[ServiceBulletin] = Field(default_factory=list)
    excluded_if_service_bulletins: list[ServiceBulletin] = Field(default_factory=list)
    manufacturing_date_constraints: Optional[ManufacturingDateConstraints] = None
    flight_hours_constraints: Optional[FlightConstraints] = None
    flight_cycles_constraints: Optional[FlightConstraints] = None
    notes: Optional[str] = None


class AirworthinessDirective(BaseModel):
    """
    Complete Airworthiness Directive (AD) information.
    Main model for validating extracted AD data.
    """
    ad_number: str
    authority: str
    issue_date: date
    effective_date: date
    title: str
    ata_chapter: str
    raw_applicability_text: str
    applicability_rules: list[ApplicabilityRule] = Field(default_factory=list)
    supersedes: list[ADReference] = Field(default_factory=list)
    superseded_by: Optional[list[ADReference]] = None
    remarks: Optional[str] = None

    @computed_field
    @property
    def ad_id(self) -> str:
        """
        Construct AD ID from authority and ad_number.
        Format: {authority}-AD-{ad_number}

        Example:
            authority="FAA", ad_number="2052-2050" -> "FAA-AD-2052-2050"
        """
        return f"{self.authority}-AD-{self.ad_number}"
