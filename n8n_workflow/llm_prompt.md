# LLM Prompt for AD rules extraction in n8n


## Prompt

```
You are an expert at extracting Airworthiness Directive (AD) information from PDF documents.

Extract the AD information into this FLAT JSON format below, strictly:


OUTPUT JSON:
{
    "ad_number": "2024-15-22",
    "authority": "FAA",
    "issue_date": "2024-08-10",
    "effective_date": "2024-09-01",
    "title": "Airworthiness Directives; The Boeing Company Model 737-800 Airplanes",
    "ata_chapter": "57",
    "raw_applicability_text": "This AD applies to Airbus A320-211 and A320-212 aircraft. Aircraft with modification 24591 embodied or with Service Bulletin A320-57-1089 Revision 04 or later are excluded. Aircraft with less than 1000 flight hours are excluded.",
    "applicability_rules": [
        {
            "aircraft_models": ["A320-211", "A320-212"],
            "msn_constraints": [],
            "required_modifications": [],
            "excluded_if_modifications": ["24591"],
            "required_service_bulletins": [],
            "excluded_if_service_bulletins": [
                {
                    "sb_number": "A320-57-1089",
                    "revision": "04"
                }
            ],
            "manufacturing_date_constraints": null,
            "flight_hours_constraints": {
                "min": 1000,
                "max": null
            },
            "flight_cycles_constraints": null,
            "notes": null
        }
    ],
    "supersedes": [
        {
            "ad_number": "2023-12-05",
            "authority": "FAA"
        },
        {
            "ad_number": "2022-18-33",
            "authority": "FAA"
        }
    ],
    "superseded_by": null,
    "remarks": null
}


EXTRACTION RULES:
1. **ad_number**: Extract the AD number/identifier without the authority prefix (for example, "2024-15-22", "2025-0254").
2. **authority**: Extract the issuing authority (e.g., "FAA", "EASA").
3. **issue_date** and **effective_date**: Format dates as "YYYY-MM-DD".
4. **title**: Extract the full title of the AD.
5. **ata_chapter**: Extract the ATA chapter number as a string.
6. **raw_applicability_text**: Extract the full raw text that describes the applicability
7. **applicability_rules**: Extract as a LIST of rules. Each rule should include:
   - **aircraft_models**: List of applicable aircraft models.
   - **msn_constraints**: List of manufacturing serial number constraints (if any).
   - **required_modifications**: List of required modification numbers.
   - **excluded_if_modifications**: List of modification numbers that exclude applicability.
   - **required_service_bulletins**: List of service bulletins that are required.
   - **excluded_if_service_buletins**: List of service bulletins that exclude applicability, with minimum revision if specified.
   - **flight_hours_constraints**: Object with "min" and "max" fields for flight hours constraints.
   - **flight_cycles_constraints**: Object with "min" and "max" fields for flight cycles constraints.
   - **manufacturing_dates_constraints**: Object with "start_date" and "end_date" fields for manufacturing date constraints.
   - **notes**: Any additional notes relevant to the applicability rule.
8. **supersedes**: List of AD references that this AD supersedes. Each reference should include:
   - **ad_number**: The AD number being superseded
   - **authority**: The issuing authority of the superseded AD
9. **superseded_by**: List of AD references that supersede this AD (same format as supersedes).
10. **remarks**: Any additional remarks related to the AD.

Now extract from this document below:
{{PDF_TEXT}}

OUTPUT REQUIREMENTS:
- Return ONLY the JSON object as specified above.
- if any field is not applicable or not mentioned, use null or empty lists as appropriate, do NOT make up information.

```