"""
AD Evaluator - Determines if an aircraft is affected by an Airworthiness Directive.
"""

import re
from typing import Optional, List, Tuple
from datetime import date

from ad_validator.models import AirworthinessDirective, ApplicabilityRule, ServiceBulletin


class AircraftInfo:
    """Aircraft information for evaluation."""

    def __init__(
        self,
        aircraft_model: str,
        msn: Optional[str] = None,
        modifications: Optional[List[str]] = None,
        service_bulletins: Optional[List[dict]] = None,
        flight_hours: Optional[int] = None,
        flight_cycles: Optional[int] = None,
        manufacturing_date: Optional[date] = None
    ):
        self.aircraft_model = aircraft_model.strip()
        self.msn = msn.strip() if msn else None
        self.modifications = modifications or []
        self.service_bulletins = service_bulletins or []
        self.flight_hours = flight_hours
        self.flight_cycles = flight_cycles
        self.manufacturing_date = manufacturing_date


class EvaluationResult:
    """Result of AD evaluation."""

    def __init__(self, result: str, reason: str, rule_matched: Optional[ApplicabilityRule] = None):
        """
        Args:
            result: "Not applicable", "Not affected", or "Affected"
            reason: Human-readable explanation
            rule_matched: The applicability rule that was matched (if any)
        """
        self.result = result
        self.reason = reason
        self.rule_matched = rule_matched

    def to_dict(self):
        return {
            "result": self.result,
            "reason": self.reason
        }


def parse_modifications_field(mods_str: str) -> Tuple[List[str], List[dict]]:
    """
    Parse modifications field from CSV format.

    Examples:
        "mod 24591 (production)" -> modifications: ["24591"]
        "SB A320-57-1089 Rev 04" -> service_bulletins: [{"sb_number": "A320-57-1089", "revision": "04"}]
        "None" -> [], []

    Returns:
        Tuple of (modifications_list, service_bulletins_list)
    """
    if not mods_str or mods_str.strip().lower() in ['none', 'null', '']:
        return [], []

    modifications = []
    service_bulletins = []

    # Parse modifications: "mod 24591" or "mod 24591 (production)"
    mod_pattern = r'mod\s+(\d+)'
    for match in re.finditer(mod_pattern, mods_str, re.IGNORECASE):
        modifications.append(match.group(1))

    # Parse service bulletins: "SB A320-57-1089 Rev 04"
    sb_pattern = r'SB\s+([\w-]+)\s+Rev\s+(\d+)'
    for match in re.finditer(sb_pattern, mods_str, re.IGNORECASE):
        service_bulletins.append({
            "sb_number": match.group(1),
            "revision": match.group(2)
        })

    return modifications, service_bulletins


def check_model_match(aircraft_model: str, rule: ApplicabilityRule) -> bool:
    """Check if aircraft model matches the rule's aircraft models."""
    if not rule.aircraft_models:
        return True  # No model restriction

    # Exact match or partial match
    aircraft_model_normalized = aircraft_model.strip().upper()
    for rule_model in rule.aircraft_models:
        rule_model_normalized = rule_model.strip().upper()
        if aircraft_model_normalized == rule_model_normalized:
            return True
        # Check partial matches (e.g., "A320" matches "A320-214")
        if aircraft_model_normalized.startswith(rule_model_normalized):
            return True

    return False


def check_msn_constraints(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check MSN constraints.

    Returns:
        (passes_check, reason_if_failed)
    """
    if not rule.msn_constraints or not aircraft.msn:
        return True, None

    if aircraft.msn not in rule.msn_constraints:
        return False, f"Aircraft MSN {aircraft.msn} not in AD's MSN constraints"

    return True, None


def check_modification_exclusions(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check if aircraft has modifications that exclude it from the AD.

    Returns:
        (is_excluded, reason_if_excluded)
    """
    if not rule.excluded_if_modifications:
        return False, None

    for aircraft_mod in aircraft.modifications:
        if aircraft_mod in rule.excluded_if_modifications:
            return True, f"Aircraft has modification {aircraft_mod} which excludes it from this AD"

    return False, None


def check_service_bulletin_exclusions(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check if aircraft has service bulletins that exclude it from the AD.

    Returns:
        (is_excluded, reason_if_excluded)
    """
    if not rule.excluded_if_service_bulletins:
        return False, None

    for aircraft_sb in aircraft.service_bulletins:
        for excluded_sb in rule.excluded_if_service_bulletins:
            # Check if SB number matches
            if aircraft_sb["sb_number"] == excluded_sb.sb_number:
                # Check revision - aircraft must have >= excluded revision
                aircraft_rev = int(aircraft_sb["revision"])
                excluded_rev = int(excluded_sb.revision)

                if aircraft_rev >= excluded_rev:
                    return True, f"Aircraft has Service Bulletin {aircraft_sb['sb_number']} Rev {aircraft_sb['revision']} which excludes it from this AD"

    return False, None


def check_required_modifications(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check if aircraft has required modifications.

    Returns:
        (has_required, reason_if_missing)
    """
    if not rule.required_modifications:
        return True, None

    for required_mod in rule.required_modifications:
        if required_mod not in aircraft.modifications:
            return False, f"Aircraft missing required modification {required_mod}"

    return True, None


def check_required_service_bulletins(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check if aircraft has required service bulletins.

    Returns:
        (has_required, reason_if_missing)
    """
    if not rule.required_service_bulletins:
        return True, None

    aircraft_sb_numbers = {sb["sb_number"] for sb in aircraft.service_bulletins}

    for required_sb in rule.required_service_bulletins:
        if required_sb.sb_number not in aircraft_sb_numbers:
            return False, f"Aircraft missing required Service Bulletin {required_sb.sb_number}"

    return True, None


def check_flight_hours_constraints(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check flight hours constraints.

    Returns:
        (passes_check, reason_if_failed)
    """
    if not rule.flight_hours_constraints or aircraft.flight_hours is None:
        return True, None

    constraints = rule.flight_hours_constraints

    if constraints.min is not None and aircraft.flight_hours < constraints.min:
        return False, f"Aircraft has {aircraft.flight_hours} flight hours, below minimum {constraints.min}"

    if constraints.max is not None and aircraft.flight_hours > constraints.max:
        return False, f"Aircraft has {aircraft.flight_hours} flight hours, above maximum {constraints.max}"

    return True, None


def check_flight_cycles_constraints(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check flight cycles constraints.

    Returns:
        (passes_check, reason_if_failed)
    """
    if not rule.flight_cycles_constraints or aircraft.flight_cycles is None:
        return True, None

    constraints = rule.flight_cycles_constraints

    if constraints.min is not None and aircraft.flight_cycles < constraints.min:
        return False, f"Aircraft has {aircraft.flight_cycles} flight cycles, below minimum {constraints.min}"

    if constraints.max is not None and aircraft.flight_cycles > constraints.max:
        return False, f"Aircraft has {aircraft.flight_cycles} flight cycles, above maximum {constraints.max}"

    return True, None


def check_manufacturing_date_constraints(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Tuple[bool, Optional[str]]:
    """
    Check manufacturing date constraints.

    Returns:
        (passes_check, reason_if_failed)
    """
    if not rule.manufacturing_date_constraints or aircraft.manufacturing_date is None:
        return True, None

    constraints = rule.manufacturing_date_constraints

    if constraints.start_date and aircraft.manufacturing_date < constraints.start_date:
        return False, f"Aircraft manufactured on {aircraft.manufacturing_date}, before start date {constraints.start_date}"

    if constraints.end_date and aircraft.manufacturing_date > constraints.end_date:
        return False, f"Aircraft manufactured on {aircraft.manufacturing_date}, after end date {constraints.end_date}"

    return True, None


def evaluate_aircraft_against_rule(aircraft: AircraftInfo, rule: ApplicabilityRule) -> Optional[EvaluationResult]:
    """
    Evaluate aircraft against a single applicability rule.

    Returns:
        EvaluationResult if rule applies (either affected or not affected)
        None if rule doesn't apply to this aircraft
    """
    # Step 1: Check if aircraft model matches
    if not check_model_match(aircraft.aircraft_model, rule):
        return None  # Rule doesn't apply to this aircraft model

    # Step 2: Check MSN constraints
    passes, reason = check_msn_constraints(aircraft, rule)
    if not passes:
        return EvaluationResult("Not affected", reason, rule)

    # Step 3: Check exclusion criteria - modifications
    is_excluded, reason = check_modification_exclusions(aircraft, rule)
    if is_excluded:
        return EvaluationResult("Not affected", reason, rule)

    # Step 4: Check exclusion criteria - service bulletins
    is_excluded, reason = check_service_bulletin_exclusions(aircraft, rule)
    if is_excluded:
        return EvaluationResult("Not affected", reason, rule)

    # Step 5: Check flight hours constraints
    passes, reason = check_flight_hours_constraints(aircraft, rule)
    if not passes:
        return EvaluationResult("Not affected", reason, rule)

    # Step 6: Check flight cycles constraints
    passes, reason = check_flight_cycles_constraints(aircraft, rule)
    if not passes:
        return EvaluationResult("Not affected", reason, rule)

    # Step 7: Check manufacturing date constraints
    passes, reason = check_manufacturing_date_constraints(aircraft, rule)
    if not passes:
        return EvaluationResult("Not affected", reason, rule)

    # Step 8: Check required modifications
    has_required, reason = check_required_modifications(aircraft, rule)
    if not has_required:
        return EvaluationResult("Not affected", reason, rule)

    # Step 9: Check required service bulletins
    has_required, reason = check_required_service_bulletins(aircraft, rule)
    if not has_required:
        return EvaluationResult("Not affected", reason, rule)

    # If all checks passed, aircraft is affected
    return EvaluationResult(
        "Affected",
        f"Aircraft matches all criteria for this AD",
        rule
    )


def evaluate_aircraft_against_ad(aircraft: AircraftInfo, ad: AirworthinessDirective) -> EvaluationResult:
    """
    Evaluate if an aircraft is affected by an Airworthiness Directive.

    Args:
        aircraft: Aircraft information
        ad: Airworthiness Directive to evaluate against

    Returns:
        EvaluationResult with outcome and reasoning
    """
    # Check each applicability rule
    for rule in ad.applicability_rules:
        result = evaluate_aircraft_against_rule(aircraft, rule)
        if result:
            return result

    # No rules matched - aircraft is not applicable
    return EvaluationResult(
        "Not applicable",
        f"Aircraft model {aircraft.aircraft_model} is not covered by this AD"
    )
