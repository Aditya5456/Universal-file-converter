"""XLSX and delimited-text conversions. Legacy XLS is not claimed for OpenPyXL."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from pathlib import Path

import pandas as pd
from openpyxl import Workbook, load_workbook

from converters.base import ConversionRoute, ConverterError, ConvertContext, ConvertResult, OptionField, check_cancel
from converters.document_converter import convert_with_libreoffice

SHEET = OptionField("sheet", "string", "Worksheet", "__all__", help="Use __all__ to export every sheet.", max_length=80)
DELIMITER = OptionField("delimiter", "enum", "Delimiter", "comma", choices=("comma", "tab", "semicolon", "pipe"))
SAFE_CSV = OptionField(
    "safe_csv",
    "boolean",
    "Neutralize spreadsheet formulas",
    True,
    help="Cells that start with =, +, -, or @ are prefixed so spreadsheet apps treat them as text.",
)
DELIMITERS = {"comma": ",", "tab": "\t", "semicolon": ";", "pipe": "|"}


def _neutralize(value: str, enabled: bool) -> str:
    if enabled and value and value[0] in "=+-@\t\r":
        return "'" + value
    return value


def _sheet_filename(name: str, index: int) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", name).strip(" .") or f"sheet-{index}"
    return cleaned[:60]


def _read_table(path: Path, delimiter: str) -> pd.DataFrame:
    frame = pd.read_csv(
        path,
        dtype=str,
        keep_default_na=False,
        sep=delimiter,
        encoding="utf-8",
        engine="python",
    )
    return frame.fillna("")


def _write_csv(path: Path, rows: list[list[str]], delimiter: str, safe: bool) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter, lineterminator="\n")
        for row in rows:
            writer.writerow([_neutralize("" if cell is None else str(cell), safe) for cell in row])


def _cell_text(value) -> str:
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _workbook_rows(path: Path, sheet_name: str) -> list[tuple[str, list[list[str]]]]:
    workbook = load_workbook(path, data_only=False, read_only=True)
    try:
        if sheet_name == "__all__":
            names = list(workbook.sheetnames)
        elif sheet_name not in workbook.sheetnames:
            raise ConverterError("VALIDATION", "That worksheet does not exist.")
        else:
            names = [sheet_name]
        tables = []
        for name in names:
            sheet = workbook[name]
            rows = [[_cell_text(cell) for cell in row] for row in sheet.iter_rows(values_only=True)]
            tables.append((name, rows or [[""]]))
        return tables
    finally:
        workbook.close()


def validate_table(path: Path) -> None:
    suffix = path.suffix.lower()
    if suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            names = [info.filename for info in archive.infolist() if not info.is_dir()]
            if not names or not all(name.endswith(".csv") or name.endswith(".tsv") for name in names):
                raise ConverterError("OUTPUT_INVALID", "The sheet archive is invalid.")
            for name in names:
                text = archive.read(name).decode("utf-8")
                rows = list(csv.reader(io.StringIO(text), delimiter="\t" if name.endswith(".tsv") else ","))
                if not rows:
                    raise ConverterError("OUTPUT_INVALID", "A sheet export is empty.")
        return
    if suffix == ".xlsx":
        workbook = load_workbook(path, read_only=True)
        try:
            if not workbook.sheetnames:
                raise ConverterError("OUTPUT_INVALID", "The workbook has no worksheets.")
        finally:
            workbook.close()
        return
    if suffix in {".csv", ".tsv"}:
        text = path.read_text(encoding="utf-8")
        rows = list(csv.reader(io.StringIO(text), delimiter="\t" if suffix == ".tsv" else ","))
        if not rows:
            raise ConverterError("OUTPUT_INVALID", "The table output is empty.")
        return
    raise ConverterError("OUTPUT_INVALID", "The table output format was not recognized.")


def convert_table(ctx: ConvertContext) -> ConvertResult:
    check_cancel(ctx)
    ctx.report("Reading table", None)
    source = ctx.options["_input_format"]
    target = ctx.output_format
    chosen_delimiter = DELIMITERS[ctx.options.get("delimiter", "comma")]
    in_delimiter = "\t" if source == "tsv" else chosen_delimiter
    out_delimiter = "\t" if target == "tsv" else chosen_delimiter
    safe = bool(ctx.options.get("safe_csv", True))
    if source == "xlsx":
        tables = _workbook_rows(ctx.input_path, ctx.options.get("sheet", "__all__"))
        if target == "xlsx":
            raise ConverterError("UNSUPPORTED_CONVERSION", "Choose a different spreadsheet output.")
        extension = "tsv" if target == "tsv" else "csv"
        if len(tables) == 1:
            destination = ctx.work_dir / f"output.{extension}"
            _write_csv(destination, tables[0][1], out_delimiter, safe)
            return ConvertResult(destination, "Formulas are exported as stored text and are not recalculated. The safe export prefixes formula-like cells.")
        archive_path = ctx.work_dir / "output.zip"
        seen_names: set[str] = set()
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for index, (name, rows) in enumerate(tables, start=1):
                payload = io.StringIO()
                writer = csv.writer(payload, delimiter=out_delimiter, lineterminator="\n")
                for row in rows:
                    writer.writerow([_neutralize(cell, safe) for cell in row])
                base_name = _sheet_filename(name, index)
                entry_name = f"{base_name}.{extension}"
                if entry_name.lower() in seen_names:
                    entry_name = f"{base_name}-{index}.{extension}"
                seen_names.add(entry_name.lower())
                archive.writestr(entry_name, payload.getvalue())
        return ConvertResult(archive_path, "Every worksheet was exported as its own file. No sheet was silently dropped.")
    frame = _read_table(ctx.input_path, in_delimiter)
    if target in {"csv", "tsv"}:
        destination = ctx.work_dir / ("output.tsv" if target == "tsv" else "output.csv")
        rows = [list(frame.columns)] + frame.astype(str).values.tolist()
        _write_csv(destination, rows, out_delimiter, safe)
        return ConvertResult(destination, "Values stay text so leading zeros are preserved. Formula-like cells are neutralized by default.")
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Sheet1"
    sheet.append(list(frame.columns))
    for row in frame.astype(str).itertuples(index=False):
        sheet.append(list(row))
    for column in sheet.columns:
        for cell in column:
            cell.number_format = "@"
    destination = ctx.work_dir / "output.xlsx"
    workbook.save(destination)
    return ConvertResult(destination, "Cells are stored as text so leading zeros and long codes are preserved.")


def _bound(source: str):
    def _convert(ctx: ConvertContext) -> ConvertResult:
        ctx.options = dict(ctx.options)
        ctx.options["_input_format"] = source
        return convert_table(ctx)

    return _convert


def build_routes() -> list[ConversionRoute]:
    routes = []
    pairs = [
        ("csv", "tsv", ("pandas", "openpyxl"), (DELIMITER, SAFE_CSV), "Comma-separated text becomes tab-separated text."),
        ("tsv", "csv", ("pandas", "openpyxl"), (DELIMITER, SAFE_CSV), "Tab-separated text becomes comma-separated text."),
        ("csv", "xlsx", ("pandas", "openpyxl"), (DELIMITER, SAFE_CSV), "One worksheet is created. Values are stored as text."),
        ("tsv", "xlsx", ("pandas", "openpyxl"), (SAFE_CSV,), "One worksheet is created. Values are stored as text."),
        ("xlsx", "csv", ("openpyxl",), (SHEET, DELIMITER, SAFE_CSV), "Multiple worksheets download as a ZIP of CSV files unless one sheet is selected."),
        ("xlsx", "tsv", ("openpyxl",), (SHEET, SAFE_CSV), "Multiple worksheets download as a ZIP of TSV files unless one sheet is selected."),
    ]
    for source, target, tools, options, notes in pairs:
        routes.append(
            ConversionRoute(
                id=f"spreadsheet.{source}.{target}",
                category="spreadsheet",
                input_format=source,
                output_format=target,
                label={"csv": "CSV", "tsv": "TSV", "xlsx": "XLSX"}[target],
                converter=_bound(source),
                required_tools=tools,
                options=options,
                validate_output=validate_table,
                notes=notes + " OpenPyXL does not read or write legacy XLS.",
            )
        )
    for source, target in (("xls", "xlsx"), ("xls", "csv"), ("ods", "xlsx"), ("ods", "csv"), ("xlsx", "ods"), ("xlsx", "pdf")):
        def _libre(ctx: ConvertContext, source=source) -> ConvertResult:
            ctx.options = dict(ctx.options)
            ctx.options["_libre_from"] = "xlsx" if source == "xlsx" else source
            return convert_with_libreoffice(ctx)

        routes.append(
            ConversionRoute(
                id=f"spreadsheet.libre.{source}.{target}",
                category="spreadsheet",
                input_format=source,
                output_format=target,
                label=target.upper(),
                converter=_libre,
                required_tools=("libreoffice",),
                options=(),
                validate_output=validate_table if target != "pdf" else __import__("converters.pdf_converter", fromlist=["validate_pdf"]).validate_pdf,
                notes="LibreOffice conversion. Legacy XLS and ODS need LibreOffice. Formulas may be recalculated by LibreOffice.",
            )
        )
    return routes
