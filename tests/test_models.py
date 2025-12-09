"""
Tests for Pydantic models.
"""

import pytest
from datetime import date
from pydantic import ValidationError

from ad_validator.models import (
    AirworthinessDirective,
    ADReference,
    ApplicabilityRule,
    ServiceBulletin,
    FlightConstraints,
    ManufacturingDateConstraints,
)


class TestADReference:
    """Tests for ADReference model."""

    def test_ad_reference_valid(self):
        """Test valid AD reference creation."""
        ref = ADReference(ad_number="2024-15-22", authority="FAA")
        assert ref.ad_number == "2024-15-22"
        assert ref.authority == "FAA"

    def test_ad_reference_id_generation(self):
        """Test AD ID is auto-generated correctly."""
        ref = ADReference(ad_number="2024-15-22", authority="FAA")
        assert ref.ad_id == "FAA-AD-2024-15-22"

    def test_ad_reference_easa(self):
        """Test EASA AD reference."""
        ref = ADReference(ad_number="2025-0254", authority="EASA")
        assert ref.ad_id == "EASA-AD-2025-0254"

    def test_ad_reference_missing_fields(self):
        """Test AD reference requires all fields."""
        with pytest.raises(ValidationError) as exc_info:
            ADReference(ad_number="2024-15-22")  # Missing authority
        assert "authority" in str(exc_info.value)


class TestServiceBulletin:
    """Tests for ServiceBulletin model."""

    def test_service_bulletin_valid(self):
        """Test valid service bulletin creation."""
        sb = ServiceBulletin(sb_number="A320-57-1089", revision="04")
        assert sb.sb_number == "A320-57-1089"
        assert sb.revision == "04"

    def test_service_bulletin_missing_fields(self):
        """Test service bulletin requires all fields."""
        with pytest.raises(ValidationError):
            ServiceBulletin(sb_number="A320-57-1089")  # Missing revision


class TestFlightConstraints:
    """Tests for FlightConstraints model."""

    def test_flight_constraints_both_values(self):
        """Test flight constraints with min and max."""
        fc = FlightConstraints(min=1000, max=5000)
        assert fc.min == 1000
        assert fc.max == 5000

    def test_flight_constraints_min_only(self):
        """Test flight constraints with min only."""
        fc = FlightConstraints(min=1000, max=None)
        assert fc.min == 1000
        assert fc.max is None

    def test_flight_constraints_max_only(self):
        """Test flight constraints with max only."""
        fc = FlightConstraints(min=None, max=5000)
        assert fc.min is None
        assert fc.max == 5000

    def test_flight_constraints_empty(self):
        """Test flight constraints with no values."""
        fc = FlightConstraints()
        assert fc.min is None
        assert fc.max is None


class TestManufacturingDateConstraints:
    """Tests for ManufacturingDateConstraints model."""

    def test_manufacturing_date_constraints(self):
        """Test manufacturing date constraints."""
        mdc = ManufacturingDateConstraints(
            start_date=date(2020, 1, 1),
            end_date=date(2023, 12, 31)
        )
        assert mdc.start_date == date(2020, 1, 1)
        assert mdc.end_date == date(2023, 12, 31)

    def test_manufacturing_date_constraints_optional(self):
        """Test manufacturing date constraints are optional."""
        mdc = ManufacturingDateConstraints()
        assert mdc.start_date is None
        assert mdc.end_date is None


class TestApplicabilityRule:
    """Tests for ApplicabilityRule model."""

    def test_applicability_rule_minimal(self):
        """Test minimal applicability rule."""
        rule = ApplicabilityRule(aircraft_models=["A320-214"])
        assert rule.aircraft_models == ["A320-214"]
        assert rule.msn_constraints == []
        assert rule.required_modifications == []
        assert rule.excluded_if_modifications == []

    def test_applicability_rule_with_constraints(self):
        """Test applicability rule with various constraints."""
        rule = ApplicabilityRule(
            aircraft_models=["A320-214", "A320-232"],
            msn_constraints=["5234", "6789"],
            required_modifications=["12345"],
            excluded_if_modifications=["24591"],
            flight_hours_constraints=FlightConstraints(min=1000, max=None)
        )
        assert len(rule.aircraft_models) == 2
        assert len(rule.msn_constraints) == 2
        assert "24591" in rule.excluded_if_modifications
        assert rule.flight_hours_constraints.min == 1000

    def test_applicability_rule_default_factory(self):
        """Test applicability rule uses default factories."""
        rule = ApplicabilityRule()
        assert isinstance(rule.aircraft_models, list)
        assert isinstance(rule.msn_constraints, list)


class TestAirworthinessDirective:
    """Tests for AirworthinessDirective model."""

    def test_airworthiness_directive_valid(self, sample_ad):
        """Test valid AD creation using fixture."""
        assert sample_ad.ad_number == "2024-15-22"
        assert sample_ad.authority == "FAA"
        assert sample_ad.ad_id == "FAA-AD-2024-15-22"

    def test_ad_id_auto_generation_faa(self):
        """Test AD ID auto-generation for FAA."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )
        assert ad.ad_id == "FAA-AD-2024-15-22"

    def test_ad_id_auto_generation_easa(self):
        """Test AD ID auto-generation for EASA."""
        ad = AirworthinessDirective(
            ad_number="2025-0254",
            authority="EASA",
            issue_date=date(2025, 11, 17),
            effective_date=date(2025, 12, 8),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )
        assert ad.ad_id == "EASA-AD-2025-0254"

    def test_ad_missing_required_fields(self):
        """Test AD requires all required fields."""
        with pytest.raises(ValidationError) as exc_info:
            AirworthinessDirective(
                ad_number="2024-15-22",
                authority="FAA"
                # Missing other required fields
            )
        errors = exc_info.value.errors()
        error_fields = {error['loc'][0] for error in errors}
        assert 'issue_date' in error_fields
        assert 'effective_date' in error_fields
        assert 'title' in error_fields

    def test_ad_invalid_date_format(self):
        """Test AD rejects invalid date format."""
        with pytest.raises(ValidationError):
            AirworthinessDirective(
                ad_number="2024-15-22",
                authority="FAA",
                issue_date="not-a-valid-date",  # Invalid date format
                effective_date=date(2024, 9, 1),
                title="Test AD",
                ata_chapter="57",
                raw_applicability_text="Test",
                applicability_rules=[],
                supersedes=[],
                superseded_by=None,
                remarks=None
            )

    def test_ad_with_supersedes(self, sample_ad):
        """Test AD with supersedes references."""
        assert len(sample_ad.supersedes) == 2
        assert sample_ad.supersedes[0].ad_id == "FAA-AD-2023-12-05"
        assert sample_ad.supersedes[1].ad_id == "FAA-AD-2022-18-33"

    def test_ad_empty_supersedes(self):
        """Test AD with empty supersedes list."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )
        assert ad.supersedes == []

    def test_ad_null_superseded_by(self, sample_ad):
        """Test AD with null superseded_by."""
        assert sample_ad.superseded_by is None

    def test_ad_with_applicability_rules(self, sample_ad):
        """Test AD with applicability rules."""
        assert len(sample_ad.applicability_rules) == 1
        rule = sample_ad.applicability_rules[0]
        assert "A320-211" in rule.aircraft_models
        assert "24591" in rule.excluded_if_modifications

    def test_ad_serialization(self, sample_ad):
        """Test AD serialization includes computed fields."""
        data = sample_ad.model_dump(mode="json")
        assert "ad_number" in data
        assert "authority" in data
        assert "ad_id" in data
        assert data["ad_id"] == "FAA-AD-2024-15-22"
        assert "supersedes" in data
        assert len(data["supersedes"]) == 2
        assert data["supersedes"][0]["ad_id"] == "FAA-AD-2023-12-05"

    def test_ad_cross_authority_supersedes(self):
        """Test AD with cross-authority supersedes."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[],
            supersedes=[
                ADReference(ad_number="2023-05-10", authority="FAA"),
                ADReference(ad_number="2022-12-01", authority="EASA")  # Cross-authority
            ],
            superseded_by=None,
            remarks=None
        )
        assert ad.supersedes[0].ad_id == "FAA-AD-2023-05-10"
        assert ad.supersedes[1].ad_id == "EASA-AD-2022-12-01"
