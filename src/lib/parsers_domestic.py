"""Parsers for Uruguayan (INE, BCU) raw files other than item-level CPI.

Every parser returns a pandas Series (or DataFrame) on a month-start or quarterly index,
with values exactly as published (no seasonal adjustment, interpolation or splicing).
"""

from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd

from .common import normalize_text, parse_month, parse_quarter_label, raw_path, read_sheet, require, monthly_index


def _rows_with_dates(sheet: pd.DataFrame, date_col: int, value_cols: dict[str, int]) -> pd.DataFrame:
    records = {}
    for row in range(sheet.shape[0]):
        month = parse_month(sheet.iat[row, date_col])
        if month is None:
            continue
        values = {name: pd.to_numeric(sheet.iat[row, col], errors="coerce") for name, col in value_cols.items()}
        if all(pd.isna(v) for v in values.values()):
            continue
        require(month not in records, f"duplicated month {month:%Y-%m}")
        records[month] = values
    return pd.DataFrame.from_dict(records, orient="index").sort_index()


def cpi_headline() -> pd.Series:
    """INE general CPI, base Oct-2022 (series back to 1937 already linked by INE)."""
    sheet = read_sheet("ine/ipc_general_base2022.xlsx")
    frame = _rows_with_dates(sheet, 0, {"cpi": 1})
    return monthly_index(frame["cpi"], "cpi_headline")


def cpi_core_ine() -> pd.DataFrame:
    """INE official core indices (IPC-CE VFC and VFCTA), base Oct-2022, from 2022-10."""
    sheet = read_sheet("ine/ipc_subyacente_transable_base2022.xlsx")
    header = [normalize_text(v) for v in sheet.iloc[0]]
    require(header[3] == "ipc ce vfc" and header[7] == "ipc ce vfcta", f"INE core: unexpected header {header[:8]}")
    body = sheet.iloc[1:].dropna(subset=[0, 2])
    body = body[pd.to_numeric(body[0], errors="coerce").notna()]
    index = pd.to_datetime(dict(year=body[0].astype(int), month=body[2].astype(int), day=1))
    frame = pd.DataFrame({"cpi_core_ine_vfc": body[3].astype(float).values,
                          "cpi_core_ine_vfcta": body[7].astype(float).values}, index=index.values)
    return frame.sort_index()


def expectations_analysts() -> pd.DataFrame:
    """BCU survey of analysts: medians of 12-month-ahead and 24-month-ahead inflation (%)."""
    sheet = read_sheet("bcu/IEES05I2_expectativas_analistas.xlsx")
    header_row = sheet.index[sheet.iloc[:, 1].astype(str).str.startswith("Fecha encuesta")][0]
    questions = {c: str(sheet.iat[header_row, c]) for c in range(sheet.shape[1]) if str(sheet.iat[header_row, c])[:2] in
                 {f"{k}." for k in range(1, 10)}}
    by_number = {label.split(".")[0]: col for col, label in questions.items()}
    require({"5", "8", "4"} <= set(by_number), f"analysts survey: questions missing, found {sorted(by_number)}")
    require("doce meses" in questions[by_number["5"]] and "veinticuatro" in questions[by_number["8"]],
            "analysts survey: question 5/8 wording changed")
    median_offset = 1  # each question block: mean, median, sd, min, max
    frame = _rows_with_dates(sheet, 1, {"exp_analysts_12m": by_number["5"] + median_offset,
                                        "exp_analysts_24m": by_number["8"] + median_offset,
                                        "exp_analysts_cy": by_number["4"] + median_offset})
    return frame


def expectations_firms() -> pd.DataFrame:
    """INE survey of firms (EEE), from 2020-10: medians, current year / next 12m / 12-24m (%)."""
    sheet = read_sheet("ine/eee_expectativas_empresarios.xlsx")
    sub = [normalize_text(v) for v in sheet.iloc[3, 4:7]]
    require(sub == ["ano corriente", "12 meses moviles", "12 a 24 meses moviles"], f"EEE: unexpected header {sub}")
    return _rows_with_dates(sheet, 0, {"exp_firms_cy": 4, "exp_firms_12m": 5, "exp_firms_24m": 6})


def wages_private() -> pd.Series:
    sheet = read_sheet("ine/ims_general_privado_publico_base2008.xls")
    require(normalize_text(sheet.iat[6, 2]) == "privado", "IMS: private-sector column moved")
    return monthly_index(_rows_with_dates(sheet, 0, {"w": 2})["w"], "wages_private")


def unemployment() -> pd.Series:
    """ECH total-country unemployment rate (%), monthly rows only (quarterly/annual rows dropped)."""
    sheet = read_sheet("ine/ech0013_tasa_desempleo.xlsx")
    records, year = {}, None
    for row in range(sheet.shape[0]):
        label = str(sheet.iat[row, 0]).strip()
        year_match = re.fullmatch(r"(\d{4})(\s*\(\d+\))*", label)  # e.g. "2015 (5)", "2017 (7) (8)"
        if year_match:
            year = int(year_match.group(1))
            continue
        month_name = normalize_text(label.split("(")[0])
        if year is None or month_name not in {"enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
                                              "setiembre", "septiembre", "octubre", "noviembre", "diciembre"}:
            continue
        value = pd.to_numeric(sheet.iat[row, 1], errors="coerce")
        if pd.notna(value):
            records[parse_month(f"{month_name} {year}")] = value
    require(len(records) > 100, "ECH: too few monthly observations parsed")
    return monthly_index(pd.Series(records), "unemployment")


def _ivfim_block(relative: str, year_col: int, month_col: int, value_col: int) -> pd.Series:
    sheet = read_sheet(relative)
    records, year = {}, None
    for row in range(sheet.shape[0]):
        year_cell = pd.to_numeric(sheet.iat[row, year_col], errors="coerce")
        if pd.notna(year_cell) and 1990 < year_cell < 2100:
            year = int(year_cell)
        month = parse_month(f"{sheet.iat[row, month_col]} {year}") if year else None
        value = pd.to_numeric(sheet.iat[row, value_col], errors="coerce")
        if month is not None and pd.notna(value):
            records[month] = value
    return pd.Series(records).sort_index()


def industrial_production() -> pd.DataFrame:
    """INE manufacturing volume index excluding the oil refinery: base 2006 and base 2018 (unspliced)."""
    old = read_sheet("ine/ivfim_base2006.xls")
    require(normalize_text(old.iat[4, 5]) == "d sin refineria", "IVFIM 2006: column moved")
    new = read_sheet("ine/ivfim_base2018.xlsx")
    require(normalize_text(new.iat[4, 3]) == "c sin refineria", "IVFIM 2018: column moved")
    return pd.DataFrame({"ip_b2006": _ivfim_block("ine/ivfim_base2006.xls", 0, 1, 5),
                         "ip_b2018": _ivfim_block("ine/ivfim_base2018.xlsx", 0, 1, 3)})


def imae() -> pd.DataFrame:
    """BCU monthly activity indicator (base 2016): original, seasonally adjusted, trend-cycle."""
    payload = json.loads(raw_path("bcu/imae_lista.json").read_text(encoding="utf-8"))
    require(payload["recordsTotal"] == len(payload["data"]), "IMAE: list truncated, raise `length`")
    rows = {}
    for row in payload["data"]:
        day, month, year = (int(x) for x in row["0"].split("/"))
        values = [float(row[str(k)].replace(".", "").replace(",", ".")) for k in (1, 2, 3)]
        rows[pd.Timestamp(year=year, month=month, day=1)] = values
    return pd.DataFrame.from_dict(rows, orient="index", columns=["imae", "imae_sa", "imae_trend"]).sort_index()


def real_effective_exchange_rate() -> pd.Series:
    sheet = read_sheet("bcu/TCRE_tipo_cambio_real_efectivo.xls")
    require(normalize_text(sheet.iat[9, 2]) == "global", "TCRE: 'Global' column moved")
    return monthly_index(_rows_with_dates(sheet, 1, {"v": 2})["v"], "reer_global")


def m1_prime_end_of_month() -> pd.Series:
    """M1' end-of-month stock (million UYU): 1998-2009 sheet joined to the 2010+ sheet (same concept)."""
    pieces = []
    for sheet_name in ("Fin de Mes dic98-dic09", "Fin de Mes"):
        sheet = read_sheet("bcu/pmam03d_agregados_monetarios.xls", sheet_name)
        labels = sheet.iloc[:, 1].astype(str)
        row = labels.index[labels.str.contains("M 1'", regex=False)][0]
        date_row = sheet.index[labels.str.strip() == "CONCEPTOS"][0]
        values = {parse_month(sheet.iat[date_row, c]): pd.to_numeric(sheet.iat[row, c], errors="coerce")
                  for c in range(2, sheet.shape[1]) if hasattr(sheet.iat[date_row, c], "year")}
        pieces.append(pd.Series(values).dropna())
    old, new = pieces
    overlap = old.index.intersection(new.index)
    require(overlap.empty or np.allclose(old[overlap], new[overlap], rtol=1e-3), "M1': sheets disagree on overlap")
    return monthly_index(pd.concat([old, new[~new.index.isin(old.index)]]), "m1_prime_eom")


def _wide_bcu_trade(relative: str, sheet_name, label_col: int, date_row: int) -> pd.DataFrame:
    sheet = read_sheet(relative, sheet_name)
    dates = {c: parse_month(sheet.iat[date_row, c]) for c in range(sheet.shape[1]) if parse_month(sheet.iat[date_row, c])}
    out = {}
    for row in range(date_row + 1, sheet.shape[0]):
        label = " ".join(str(sheet.iat[row, c]) for c in range(label_col + 1) if str(sheet.iat[row, c]) != "nan").strip()
        values = pd.to_numeric(pd.Series({d: sheet.iat[row, c] for c, d in dates.items()}), errors="coerce")
        if label and values.notna().any():
            out[label] = values
    return pd.DataFrame(out)


def export_prices() -> pd.DataFrame:
    """BCU export price indices (USD) by CIIU group; the 2025+ sheet continues the same base."""
    old = _wide_bcu_trade("bcu/web_exp_ciiu_ip_precios_exportacion.xls", 0, 2, 7)
    new = _wide_bcu_trade("bcu/web_exp_ciiu_ip_precios_exportacion.xls", 1, 2, 7)
    require(list(old.columns) == list(new.columns), "export prices: sheets have different rows")
    return pd.concat([old, new]).sort_index()


def import_prices() -> pd.DataFrame:
    return _wide_bcu_trade("bcu/web_imp_gce_ip_precios_importacion.xls", 0, 1, 7)


def national_accounts_base2005(relative: str) -> pd.DataFrame:
    sheet = read_sheet(relative)
    header = sheet.index[sheet.iloc[:, 2].astype(str).str.match(r"\s*I+V?\s+\d{4}")][0]
    columns = {c: parse_quarter_label(sheet.iat[header, c]) for c in range(2, sheet.shape[1])}
    out = {}
    for row in range(header + 1, sheet.shape[0]):
        code, name = str(sheet.iat[row, 0]).strip(), str(sheet.iat[row, 1]).strip()
        values = pd.Series({q: pd.to_numeric(sheet.iat[row, c], errors="coerce") for c, q in columns.items() if q})
        if values.notna().sum() > 4:
            out[f"{code} | {name}"] = values
    return pd.DataFrame(out)


def national_accounts_base2016(relative: str) -> pd.DataFrame:
    sheet = read_sheet(relative)
    header = sheet.index[sheet.iloc[:, 5].astype(str).str.match(r"\s*I+V?\s+\d{4}")][0]
    columns = {c: parse_quarter_label(sheet.iat[header, c]) for c in range(5, sheet.shape[1])}
    out = {}
    for row in range(header + 1, sheet.shape[0]):
        code, name = str(sheet.iat[row, 0]).strip(), str(sheet.iat[row, 1]).strip()
        values = pd.Series({q: pd.to_numeric(sheet.iat[row, c], errors="coerce") for c, q in columns.items() if q})
        if values.notna().sum() > 4:
            out[f"{code} | {name}"] = values
    return pd.DataFrame(out)


def pick(frame: pd.DataFrame, pattern: str) -> pd.Series:
    """Select exactly one column whose normalised label matches `pattern`."""
    hits = [c for c in frame.columns if re.search(pattern, normalize_text(c))]
    require(len(hits) == 1, f"pick({pattern!r}): expected one column, got {hits}")
    return frame[hits[0]]
