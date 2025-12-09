"""
Tests for AD evaluation engine.

This is the most critical test module as it tests the core business logic.
"""

import pytest
from datetime import date

from ad_validator.models import (
    AirworthinessDirective,
    ADReference,
    ApplicabilityRule,
    ServiceBulletin,
    FlightConstraints,
    ManufacturingDateConstraints,
)
from ad_validator.evaluator import (
    AircraftInfo,
    evaluate_aircraft_against_ad,
    evaluate_aircraft_against_rule,
    parse_modifications_field,
    check_model_match,
    check_modification_exclusions,
    check_service_bulletin_exclusions,
    check_flight_hours_constraints,
    check_flight_cycles_constraints,
)


class TestParseModificationsField:
    """Tests for parsing modification strings from CSV."""

    def test_parse_single_modification(self):
        """Test parsing single modification."""
        mods, sbs = parse_modifications_field("mod 24591")
        assert mods == ["24591"]
        assert sbs == []

    def test_parse_modification_with_production_note(self):
        """Test parsing modification with (production) note."""
        mods, sbs = parse_modifications_field("mod 24591 (production)")
        assert mods == ["24591"]
        assert sbs == []

    def test_parse_service_bulletin(self):
        """Test parsing service bulletin."""
        mods, sbs = parse_modifications_field("SB A320-57-1089 Rev 04")
        assert mods == []
        assert len(sbs) == 1
        assert sbs[0]["sb_number"] == "A320-57-1089"
        assert sbs[0]["revision"] == "04"

    def test_parse_none_value(self):
        """Test parsing None or empty values."""
        mods, sbs = parse_modifications_field("None")
        assert mods == []
        assert sbs == []

        mods, sbs = parse_modifications_field("")
        assert mods == []
        assert sbs == []

        mods, sbs = parse_modifications_field("null")
        assert mods == []
        assert sbs == []

    def test_parse_multiple_modifications(self):
        """Test parsing multiple modifications."""
        mods, sbs = parse_modifications_field("mod 12345 mod 67890")
        assert "12345" in mods
        assert "67890" in mods


class TestModelMatching:
    """Tests for aircraft model matching."""

    def test_exact_model_match(self):
        """Test exact model match."""
        rule = ApplicabilityRule(aircraft_models=["A320-214"])
        assert check_model_match("A320-214", rule) is True

    def test_partial_model_match(self):
        """Test partial model match (A320 matches A320-214)."""
        rule = ApplicabilityRule(aircraft_models=["A320"])
        assert check_model_match("A320-214", rule) is True

    def test_model_no_match(self):
        """Test model no match."""
        rule = ApplicabilityRule(aircraft_models=["A321-111"])
        assert check_model_match("A320-214", rule) is False

    def test_empty_model_list_matches_all(self):
        """Test empty model list matches all aircraft."""
        rule = ApplicabilityRule(aircraft_models=[])
        assert check_model_match("A320-214", rule) is True

    def test_case_insensitive_match(self):
        """Test model matching is case-insensitive."""
        rule = ApplicabilityRule(aircraft_models=["a320-214"])
        assert check_model_match("A320-214", rule) is True


class TestModificationExclusions:
    """Tests for modification exclusion logic."""

    def test_aircraft_with_excluded_modification(self, sample_aircraft_with_mod):
        """Test aircraft with excluded modification."""
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            excluded_if_modifications=["24591"]
        )
        is_excluded, reason = check_modification_exclusions(sample_aircraft_with_mod, rule)
        assert is_excluded is True
        assert "24591" in reason

    def test_aircraft_without_excluded_modification(self, sample_aircraft):
        """Test aircraft without excluded modification."""
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            excluded_if_modifications=["24591"]
        )
        is_excluded, reason = check_modification_exclusions(sample_aircraft, rule)
        assert is_excluded is False
        assert reason is None

    def test_no_excluded_modifications(self, sample_aircraft):
        """Test when rule has no excluded modifications."""
        rule = ApplicabilityRule(aircraft_models=["A320-211"])
        is_excluded, reason = check_modification_exclusions(sample_aircraft, rule)
        assert is_excluded is False
        assert reason is None


class TestServiceBulletinExclusions:
    """Tests for service bulletin exclusion logic."""

    def test_aircraft_with_excluded_sb(self, sample_aircraft_with_sb):
        """Test aircraft with excluded service bulletin."""
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            excluded_if_service_bulletins=[
                ServiceBulletin(sb_number="A320-57-1089", revision="04")
            ]
        )
        is_excluded, reason = check_service_bulletin_exclusions(sample_aircraft_with_sb, rule)
        assert is_excluded is True
        assert "A320-57-1089" in reason

    def test_aircraft_with_higher_sb_revision(self):
        """Test aircraft with higher SB revision is excluded."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="7456",
            modifications=[],
            service_bulletins=[{"sb_number": "A320-57-1089", "revision": "06"}],  # Higher revision
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            excluded_if_service_bulletins=[
                ServiceBulletin(sb_number="A320-57-1089", revision="04")
            ]
        )
        is_excluded, reason = check_service_bulletin_exclusions(aircraft, rule)
        assert is_excluded is True

    def test_aircraft_with_lower_sb_revision_not_excluded(self):
        """Test aircraft with lower SB revision is not excluded."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="7456",
            modifications=[],
            service_bulletins=[{"sb_number": "A320-57-1089", "revision": "02"}],  # Lower revision
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            excluded_if_service_bulletins=[
                ServiceBulletin(sb_number="A320-57-1089", revision="04")
            ]
        )
        is_excluded, reason = check_service_bulletin_exclusions(aircraft, rule)
        assert is_excluded is False


class TestFlightConstraints:
    """Tests for flight hours and cycles constraints."""

    def test_flight_hours_within_range(self):
        """Test flight hours within range."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_hours=1500
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            flight_hours_constraints=FlightConstraints(min=1000, max=2000)
        )
        passes, reason = check_flight_hours_constraints(aircraft, rule)
        assert passes is True
        assert reason is None

    def test_flight_hours_below_minimum(self):
        """Test flight hours below minimum."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_hours=500
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            flight_hours_constraints=FlightConstraints(min=1000, max=None)
        )
        passes, reason = check_flight_hours_constraints(aircraft, rule)
        assert passes is False
        assert "500" in reason
        assert "1000" in reason

    def test_flight_hours_above_maximum(self):
        """Test flight hours above maximum."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_hours=3000
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            flight_hours_constraints=FlightConstraints(min=None, max=2000)
        )
        passes, reason = check_flight_hours_constraints(aircraft, rule)
        assert passes is False
        assert "3000" in reason
        assert "2000" in reason

    def test_flight_hours_null_value(self):
        """Test null flight hours passes (no constraint)."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_hours=None
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            flight_hours_constraints=FlightConstraints(min=1000, max=None)
        )
        passes, reason = check_flight_hours_constraints(aircraft, rule)
        assert passes is True

    def test_flight_cycles_constraints(self):
        """Test flight cycles constraints work similarly."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_cycles=500
        )
        rule = ApplicabilityRule(
            aircraft_models=["A320-211"],
            flight_cycles_constraints=FlightConstraints(min=1000, max=None)
        )
        passes, reason = check_flight_cycles_constraints(aircraft, rule)
        assert passes is False
        assert "500" in reason


class TestEvaluationIntegration:
    """Integration tests for complete evaluation logic."""

    def test_aircraft_affected_baseline(self, sample_aircraft, sample_ad):
        """Test baseline: aircraft with no exclusions is affected."""
        result = evaluate_aircraft_against_ad(sample_aircraft, sample_ad)
        assert result.result == "Affected"
        assert "matches all criteria" in result.reason

    def test_aircraft_not_affected_excluded_modification(self, sample_aircraft_with_mod, sample_ad):
        """Test aircraft with excluded modification is not affected."""
        result = evaluate_aircraft_against_ad(sample_aircraft_with_mod, sample_ad)
        assert result.result == "Not affected"
        assert "24591" in result.reason

    def test_aircraft_not_affected_excluded_sb(self, sample_aircraft_with_sb, sample_ad):
        """Test aircraft with excluded SB is not affected."""
        result = evaluate_aircraft_against_ad(sample_aircraft_with_sb, sample_ad)
        assert result.result == "Not affected"
        assert "A320-57-1089" in result.reason

    def test_aircraft_not_applicable_different_model(self, sample_ad):
        """Test aircraft with different model is not applicable."""
        aircraft = AircraftInfo(
            aircraft_model="MD-11",
            msn="48123"
        )
        result = evaluate_aircraft_against_ad(aircraft, sample_ad)
        assert result.result == "Not applicable"
        assert "MD-11" in result.reason

    def test_aircraft_not_affected_low_flight_hours(self, sample_ad):
        """Test aircraft below minimum flight hours is not affected."""
        aircraft = AircraftInfo(
            aircraft_model="A320-211",
            msn="5234",
            flight_hours=500  # Below minimum of 1000
        )
        result = evaluate_aircraft_against_ad(aircraft, sample_ad)
        assert result.result == "Not affected"
        assert "flight hours" in result.reason.lower()

    def test_multiple_applicability_rules(self):
        """Test AD with multiple applicability rules."""
        ad = AirworthinessDirective(
            ad_number="2025-0254",
            authority="EASA",
            issue_date=date(2025, 11, 17),
            effective_date=date(2025, 12, 8),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[
                ApplicabilityRule(
                    aircraft_models=["A320-211", "A320-212"],
                    excluded_if_modifications=["24591"]
                ),
                ApplicabilityRule(
                    aircraft_models=["A321-111", "A321-112"],
                    excluded_if_modifications=["24977"]
                )
            ],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )

        # Test A320 aircraft
        aircraft_a320 = AircraftInfo(aircraft_model="A320-211", msn="5234")
        result = evaluate_aircraft_against_ad(aircraft_a320, ad)
        assert result.result == "Affected"

        # Test A321 aircraft
        aircraft_a321 = AircraftInfo(aircraft_model="A321-111", msn="8123")
        result = evaluate_aircraft_against_ad(aircraft_a321, ad)
        assert result.result == "Affected"

        # Test A321 with excluded mod
        aircraft_a321_excluded = AircraftInfo(
            aircraft_model="A321-111",
            msn="364",
            modifications=["24977"]
        )
        result = evaluate_aircraft_against_ad(aircraft_a321_excluded, ad)
        assert result.result == "Not affected"

    def test_empty_applicability_rules(self):
        """Test AD with no applicability rules."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[],  # No rules
            supersedes=[],
            superseded_by=None,
            remarks=None
        )
        aircraft = AircraftInfo(aircraft_model="A320-214", msn="5234")
        result = evaluate_aircraft_against_ad(aircraft, ad)
        assert result.result == "Not applicable"

    def test_rule_with_msn_constraints(self):
        """Test rule with MSN constraints."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[
                ApplicabilityRule(
                    aircraft_models=["A320-214"],
                    msn_constraints=["5234", "6789"]
                )
            ],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )

        # MSN in constraints
        aircraft_in = AircraftInfo(aircraft_model="A320-214", msn="5234")
        result = evaluate_aircraft_against_ad(aircraft_in, ad)
        assert result.result == "Affected"

        # MSN not in constraints
        aircraft_out = AircraftInfo(aircraft_model="A320-214", msn="9999")
        result = evaluate_aircraft_against_ad(aircraft_out, ad)
        assert result.result == "Not affected"

    def test_rule_with_required_modifications(self):
        """Test rule with required modifications."""
        ad = AirworthinessDirective(
            ad_number="2024-15-22",
            authority="FAA",
            issue_date=date(2024, 8, 10),
            effective_date=date(2024, 9, 1),
            title="Test AD",
            ata_chapter="57",
            raw_applicability_text="Test",
            applicability_rules=[
                ApplicabilityRule(
                    aircraft_models=["A320-214"],
                    required_modifications=["12345"]
                )
            ],
            supersedes=[],
            superseded_by=None,
            remarks=None
        )

        # Has required modification
        aircraft_with = AircraftInfo(
            aircraft_model="A320-214",
            msn="5234",
            modifications=["12345"]
        )
        result = evaluate_aircraft_against_ad(aircraft_with, ad)
        assert result.result == "Affected"

        # Missing required modification
        aircraft_without = AircraftInfo(
            aircraft_model="A320-214",
            msn="5234",
            modifications=[]
        )
        result = evaluate_aircraft_against_ad(aircraft_without, ad)
        assert result.result == "Not affected"
        assert "missing required modification" in result.reason.lower()
