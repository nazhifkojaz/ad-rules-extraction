#!/usr/bin/env python3
"""
Script to evaluate test.csv aircraft against all ADs in the database.
Outputs results in the format matching result_example.csv.

Usage:
    python scripts/evaluate_test_data.py
"""

import csv
import json
import sys
from pathlib import Path

# Add parent directory to path to import ad_validator
sys.path.insert(0, str(Path(__file__).parent.parent))

from ad_validator.models import AirworthinessDirective
from ad_validator.evaluator import (
    AircraftInfo,
    evaluate_aircraft_against_ad,
    parse_modifications_field
)


def load_ad_rules(data_file: Path) -> dict:
    """Load AD rules from JSON file."""
    if not data_file.exists():
        print(f"Error: AD rules file not found at {data_file}")
        print("Please add ADs to the database first using the /merge endpoint.")
        sys.exit(1)

    with open(data_file, 'r') as f:
        ad_data = json.load(f)

    # Convert to dict keyed by ad_id
    ads = {}
    for ad_dict in ad_data.get("ads", []):
        ad = AirworthinessDirective(**ad_dict)
        ads[ad.ad_id] = ad

    return ads


def evaluate_test_data():
    """Evaluate test.csv and output results."""
    # File paths
    project_root = Path(__file__).parent.parent
    input_file = project_root / "data" / "test.csv"
    output_file = project_root / "data" / "results.csv"
    ad_rules_file = project_root / "data" / "ad_rules.json"

    # Check if input file exists
    if not input_file.exists():
        print(f"Error: Input file not found at {input_file}")
        sys.exit(1)

    # Load ADs
    print(f"Loading AD rules from {ad_rules_file}...")
    ads = load_ad_rules(ad_rules_file)

    if not ads:
        print("Error: No ADs found in database. Please add ADs first.")
        sys.exit(1)

    print(f"✓ Loaded {len(ads)} ADs from database")
    print(f"  AD IDs: {', '.join(ads.keys())}")

    # Read input CSV
    print(f"\nReading test data from {input_file}...")
    with open(input_file, 'r') as f:
        reader = csv.DictReader(f)
        # Strip whitespace from headers
        reader.fieldnames = [field.strip() for field in reader.fieldnames]
        aircraft_list = list(reader)

    print(f"✓ Read {len(aircraft_list)} aircraft")

    # Prepare output data
    results = []

    print(f"\nEvaluating aircraft against {len(ads)} ADs...")
    print("-" * 80)

    for idx, aircraft_row in enumerate(aircraft_list, 1):
        aircraft_model = aircraft_row.get('aircraft_model', '').strip()
        msn = aircraft_row.get('msn', '').strip()
        modifications_str = aircraft_row.get('modifications', '').strip()

        # Parse modifications
        modifications, service_bulletins = parse_modifications_field(modifications_str)

        # Create aircraft info
        aircraft = AircraftInfo(
            aircraft_model=aircraft_model,
            msn=msn,
            modifications=modifications,
            service_bulletins=service_bulletins
        )

        # Evaluate against each AD
        row_result = {
            'aircraft_model': aircraft_model,
            'msn': msn,
            'modifications': modifications_str
        }

        for ad_id, ad in ads.items():
            result = evaluate_aircraft_against_ad(aircraft, ad)
            row_result[ad_id] = result.result

        results.append(row_result)

        # Print progress with details
        print(f"[{idx}/{len(aircraft_list)}] {aircraft_model} (MSN: {msn})")
        for ad_id in ads.keys():
            print(f"      {ad_id}: {row_result[ad_id]}")

    print("-" * 80)

    # Write output CSV
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # Column headers: aircraft info + AD IDs
    fieldnames = ['aircraft_model', 'msn', 'modifications'] + sorted(ads.keys())

    print(f"\nWriting results to {output_file}...")
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"✓ Results written to {output_file}")

    # Print summary statistics
    print(f"\n{'='*80}")
    print("Summary")
    print(f"{'='*80}")
    print(f"Total aircraft evaluated: {len(aircraft_list)}")
    print(f"Total ADs checked: {len(ads)}")
    print(f"Output file: {output_file}")

    # Count results by status
    for ad_id in sorted(ads.keys()):
        affected = sum(1 for r in results if r[ad_id] == "Affected")
        not_affected = sum(1 for r in results if r[ad_id] == "Not affected")
        not_applicable = sum(1 for r in results if r[ad_id] == "Not applicable")

        print(f"\n{ad_id}:")
        print(f"  Affected: {affected}")
        print(f"  Not affected: {not_affected}")
        print(f"  Not applicable: {not_applicable}")

    print(f"{'='*80}\n")


if __name__ == "__main__":
    evaluate_test_data()
