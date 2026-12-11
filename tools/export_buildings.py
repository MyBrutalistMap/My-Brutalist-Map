#!/usr/bin/env python3
"""Export the public My Brutalist Map dataset from the master Excel workbook.

The workbook remains the single source of truth. This script validates every
non-empty building row and writes a browser-friendly JavaScript data file. A
JavaScript file is used instead of JSON so the map also works when index.html
is opened directly from a computer (file://), without a local web server.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


SHEET_NAME = "Listado Def"
FIRST_DATA_ROW = 3
CODE_RE = re.compile(r"^(\d{4})-([A-Z]{3})-(\d{4})$")
TRUE_VALUES = {"1", "TRUE", "YES", "Y", "SI", "SÍ", "VINCULADO", "LINKED"}
DATA_SCRIPT_PATTERN = re.compile(
    r'(?P<prefix>src=["\']assets/data/buildings-data\.js)'
    r'(?:\?v=[^"\']*)?'
    r'(?P<quote>["\'])'
)


class ValidationError(Exception):
    """Raised when the workbook cannot safely be exported."""


def clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def as_year(value: Any, row: int) -> int:
    try:
        year = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Row {row}: invalid year {value!r}.") from exc
    if not 1800 <= year <= 2100:
        raise ValidationError(f"Row {row}: year {year} is outside 1800–2100.")
    return year


def parse_coords(value: Any, row: int) -> list[float]:
    parts = [part.strip() for part in clean(value).split(",")]
    if len(parts) != 2:
        raise ValidationError(
            f"Row {row}: coordinates must be 'latitude, longitude', got {value!r}."
        )
    try:
        latitude, longitude = (float(part) for part in parts)
    except ValueError as exc:
        raise ValidationError(f"Row {row}: invalid coordinates {value!r}.") from exc
    if not -90 <= latitude <= 90:
        raise ValidationError(f"Row {row}: latitude {latitude} is outside -90–90.")
    if not -180 <= longitude <= 180:
        raise ValidationError(f"Row {row}: longitude {longitude} is outside -180–180.")
    return [latitude, longitude]


def is_true(value: Any) -> bool:
    return clean(value).upper() in TRUE_VALUES


def required(value: Any, label: str, row: int) -> str:
    result = clean(value)
    if not result:
        raise ValidationError(f"Row {row}: missing {label}.")
    return result


def build_record(values: tuple[Any, ...], row: int, warnings: list[str]) -> dict[str, Any]:
    """Build one public record from columns A–T of a worksheet row."""

    def column(number: int) -> Any:
        return values[number - 1] if number <= len(values) else None

    raw_code = required(column(3), "Code (column C)", row).upper()
    match = CODE_RE.fullmatch(raw_code)
    if not match:
        raise ValidationError(
            f"Row {row}: code {raw_code!r} must follow YYYY-CCC-NNNN."
        )

    raw_year, raw_country_code, suffix = match.groups()
    year = as_year(column(6), row)
    country_code = required(column(8), "country code (column H)", row).upper()
    if not re.fullmatch(r"[A-Z]{3}", country_code):
        raise ValidationError(
            f"Row {row}: country code {country_code!r} must contain three letters."
        )

    normalised_code = f"{year:04d}-{country_code}-{suffix}"
    if raw_code != normalised_code:
        warnings.append(
            f"Row {row}: {raw_code} was normalised to {normalised_code} "
            "using the Year and Country Code columns."
        )
    elif int(raw_year) != year or raw_country_code != country_code:
        # Defensive branch; the equality above normally covers both cases.
        warnings.append(f"Row {row}: code was normalised to {normalised_code}.")

    record = {
        "id": normalised_code,
        "name": required(column(11), "name (column K)", row),
        "city": required(column(10), "city (column J)", row),
        "country": required(column(9), "country (column I)", row),
        "countryCode": country_code,
        "continent": required(column(7), "continent (column G)", row),
        "coords": parse_coords(column(16), row),
        "year": year,
        "architects": required(column(14), "architects (column N)", row),
        "type": required(column(12), "type (column L)", row),
        "condition": required(column(13), "condition (column M)", row),
        "hasPage": is_true(column(20)),
        "media": {
            "pictures": is_true(column(17)),
            "plans": is_true(column(18)),
            "sections": is_true(column(19)),
        },
    }
    record["pageUrl"] = f"buildings/{normalised_code}/index.html" if record["hasPage"] else None
    return record


def export(
    input_path: Path,
    output_path: Path,
    sheet_name: str,
    site_root: Path | None,
) -> tuple[list[dict[str, Any]], list[str]]:
    if not input_path.is_file():
        raise ValidationError(f"Workbook not found: {input_path}")

    workbook = load_workbook(input_path, data_only=True, read_only=True)
    if sheet_name not in workbook.sheetnames:
        raise ValidationError(
            f"Sheet {sheet_name!r} not found. Available sheets: {', '.join(workbook.sheetnames)}"
        )
    ws = workbook[sheet_name]

    records: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_codes: dict[str, int] = {}
    seen_locations: dict[tuple[float, float], int] = {}

    rows = ws.iter_rows(min_row=FIRST_DATA_ROW, max_col=20, values_only=True)
    for row, values in enumerate(rows, start=FIRST_DATA_ROW):
        if not clean(values[10] if len(values) > 10 else None):
            continue
        record = build_record(values, row, warnings)

        if record["id"] in seen_codes:
            raise ValidationError(
                f"Rows {seen_codes[record['id']]} and {row}: duplicate code {record['id']}."
            )
        seen_codes[record["id"]] = row

        location = tuple(record["coords"])
        if location in seen_locations:
            warnings.append(
                f"Rows {seen_locations[location]} and {row}: identical coordinates {location}."
            )
        else:
            seen_locations[location] = row

        if site_root and record["pageUrl"]:
            page_path = site_root / record["pageUrl"]
            if not page_path.is_file():
                warnings.append(
                    f"Row {row}: linked page is not present yet: {record['pageUrl']}"
                )

        records.append(record)

    if not records:
        raise ValidationError("No buildings were found in the workbook.")

    records.sort(key=lambda item: (item["country"].casefold(), item["city"].casefold(), item["year"], item["name"].casefold()))
    return records, warnings


def render_javascript(records: list[dict[str, Any]]) -> tuple[str, str]:
    payload = json.dumps(records, ensure_ascii=False, indent=2)
    version = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]
    content = (
        "// Generated automatically from private/Control_def.xlsx. Do not edit by hand.\n"
        f"window.MY_BRUTALIST_MAP_DATA = {payload};\n"
        "window.MY_BRUTALIST_MAP_META = Object.freeze({\n"
        "  schemaVersion: 1,\n"
        f"  count: {len(records)},\n"
        f'  dataVersion: "{version}"\n'
        "});\n"
    )
    return content, version


def render_versioned_index(index_path: Path, version: str) -> str:
    if not index_path.is_file():
        raise ValidationError(f"Website index not found: {index_path}")
    source = index_path.read_text(encoding="utf-8")
    updated, replacements = DATA_SCRIPT_PATTERN.subn(
        lambda match: f'{match.group("prefix")}?v={version}{match.group("quote")}',
        source,
    )
    if replacements != 1:
        raise ValidationError(
            "The index must contain exactly one assets/data/buildings-data.js script."
        )
    return updated


def write_text_if_changed(path: Path, content: str) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file() and path.read_text(encoding="utf-8") == content:
        return False
    path.write_text(content, encoding="utf-8", newline="\n")
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate the master Excel workbook and export the public map data."
    )
    parser.add_argument("--input", type=Path, required=True, help="Path to Control_def.xlsx")
    parser.add_argument("--output", type=Path, required=True, help="Output buildings-data.js")
    parser.add_argument("--sheet", default=SHEET_NAME, help=f"Worksheet name (default: {SHEET_NAME})")
    parser.add_argument("--site-root", type=Path, help="Optional project root used to check linked pages")
    parser.add_argument("--check-only", action="store_true", help="Validate without writing data")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        records, warnings = export(args.input, args.output, args.sheet, args.site_root)
        if warnings:
            print("Warnings:")
            for warning in warnings:
                print(f"  - {warning}")
        if args.strict and warnings:
            raise ValidationError(f"Strict mode stopped the export because there are {len(warnings)} warning(s).")
        if not args.check_only:
            javascript, version = render_javascript(records)
            index_path = args.site_root / "index.html" if args.site_root else None
            versioned_index = render_versioned_index(index_path, version) if index_path else None

            write_text_if_changed(args.output, javascript)
            if index_path and versioned_index is not None:
                write_text_if_changed(index_path, versioned_index)

            print(f"Exported {len(records)} buildings to {args.output}")
            print(f"Updated browser cache version to {version}")
        else:
            print(f"Validation passed for {len(records)} buildings.")
        return 0
    except ValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
