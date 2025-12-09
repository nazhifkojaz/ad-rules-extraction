#!/usr/bin/env python3
"""
CLI tool for evaluating aircraft against Airworthiness Directives.

Usage:
    # Single aircraft evaluation
    python evaluate_cli.py --model "A320-214" --msn "5234" --modifications "mod 24591" --ad-id "2024-15-22"

    # Batch evaluation from CSV
    python evaluate_cli.py --input data/test.csv --output data/results.csv
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import List, Dict

from ad_validator.models import AirworthinessDirective
from ad_validator.evaluator import (
    AircraftInfo,
    evaluate_aircraft_against_ad,
    parse_modifications_field
)


def load_ad_rules(data_file: Path = None) -> Dict[str, AirworthinessDirective]:
    """Load AD rules from JSON file."""
    if data_file is None:
        data_file = Path(__file__).parent / "data" / "ad_rules.json"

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


def evaluate_single_aircraft(args):
    """Evaluate a single aircraft against an AD."""
    ads = load_ad_rules()

    # Check if AD exists
    if args.ad_id not in ads:
        print(f"Error: AD '{args.ad_id}' not found in database")
        print(f"Available ADs: {', '.join(ads.keys())}")
        sys.exit(1)

    ad = ads[args.ad_id]

    # Parse modifications if provided as string
    modifications = []
    service_bulletins = []
    if args.modifications:
        modifications, service_bulletins = parse_modifications_field(args.modifications)

    # Create aircraft info
    aircraft = AircraftInfo(
        aircraft_model=args.model,
        msn=args.msn,
        modifications=modifications,
        service_bulletins=service_bulletins,
        flight_hours=args.flight_hours,
        flight_cycles=args.flight_cycles
    )

    # Evaluate
    result = evaluate_aircraft_against_ad(aircraft, ad)

    # Print results
    print(f"\n{'='*60}")
    print(f"Aircraft Evaluation Result")
    print(f"{'='*60}")
    print(f"Aircraft Model: {aircraft.aircraft_model}")
    print(f"MSN: {aircraft.msn or 'N/A'}")
    print(f"Modifications: {', '.join(modifications) if modifications else 'None'}")
    print(f"Service Bulletins: {len(service_bulletins)} found")
    print(f"\nAD: {ad.ad_id} - {ad.title}")
    print(f"\nResult: {result.result}")
    print(f"Reason: {result.reason}")
    print(f"{'='*60}\n")


def evaluate_batch_csv(args):
    """Evaluate multiple aircraft from CSV file."""
    input_file = Path(args.input)
    output_file = Path(args.output) if args.output else None

    if not input_file.exists():
        print(f"Error: Input file not found at {input_file}")
        sys.exit(1)

    # Load ADs
    ads = load_ad_rules()

    if not ads:
        print("Error: No ADs found in database. Please add ADs first.")
        sys.exit(1)

    print(f"Loaded {len(ads)} ADs from database")
    print(f"AD IDs: {', '.join(ads.keys())}")

    # Read input CSV
    with open(input_file, 'r') as f:
        reader = csv.DictReader(f)
        # Strip whitespace from headers
        reader.fieldnames = [field.strip() for field in reader.fieldnames]
        aircraft_list = list(reader)

    print(f"\nEvaluating {len(aircraft_list)} aircraft...")

    # Prepare output data
    results = []

    for aircraft_row in aircraft_list:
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

        # Print progress
        print(f"  ✓ {aircraft_model} (MSN: {msn})")

    # Write output CSV if specified
    if output_file:
        output_file.parent.mkdir(parents=True, exist_ok=True)

        fieldnames = ['aircraft_model', 'msn', 'modifications'] + list(ads.keys())

        with open(output_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(results)

        print(f"\n✓ Results written to {output_file}")
    else:
        # Print results to console
        print(f"\n{'='*80}")
        print("Evaluation Results")
        print(f"{'='*80}")

        for result in results:
            print(f"\n{result['aircraft_model']} (MSN: {result['msn']})")
            for ad_id in ads.keys():
                print(f"  {ad_id}: {result[ad_id]}")

    print(f"\n✓ Evaluation complete!")


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate aircraft against Airworthiness Directives",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Evaluate single aircraft
  python evaluate_cli.py --model "A320-214" --msn "5234" --modifications "mod 24591" --ad-id "2024-15-22"

  # Batch evaluation from CSV
  python evaluate_cli.py --input data/test.csv --output data/results.csv
        """
    )

    # Single aircraft mode
    parser.add_argument('--model', type=str, help='Aircraft model (e.g., A320-214)')
    parser.add_argument('--msn', type=str, help='Manufacturing serial number')
    parser.add_argument('--modifications', type=str, help='Modifications string (e.g., "mod 24591")')
    parser.add_argument('--flight-hours', type=int, help='Flight hours')
    parser.add_argument('--flight-cycles', type=int, help='Flight cycles')
    parser.add_argument('--ad-id', type=str, help='AD ID to evaluate against')

    # Batch mode
    parser.add_argument('--input', '-i', type=str, help='Input CSV file for batch evaluation')
    parser.add_argument('--output', '-o', type=str, help='Output CSV file for results')

    args = parser.parse_args()

    # Determine mode
    if args.input:
        # Batch mode
        evaluate_batch_csv(args)
    elif args.model and args.ad_id:
        # Single aircraft mode
        evaluate_single_aircraft(args)
    else:
        parser.print_help()
        print("\nError: Please provide either:")
        print("  1. --model and --ad-id for single aircraft evaluation")
        print("  2. --input for batch CSV evaluation")
        sys.exit(1)


if __name__ == "__main__":
    main()
