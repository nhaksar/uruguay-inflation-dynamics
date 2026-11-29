"""Parsers for external and API-based raw files (IMF, BIS, OECD, ECB, BCB, INDEC, World Bank, EIA, BCU trade)."""

from __future__ import annotations

import json

import pandas as pd

from .common import normalize_text, parse_month, raw_path, read_sheet, require, monthly_index


def _sdmx_monthly(period: pd.Series) -> pd.DatetimeIndex:
    return pd.to_datetime(period.str.replace("-M", "-"), format="%Y-%m")


def imf_interest_rates(country: str) -> pd.DataFrame:
    """IMF MFS interest rates (% per year), monthly. Columns named by IMF indicator stem."""
    frame = pd.read_csv(raw_path(f"imf/mfs_ir_{country}.csv"))
    frame = frame[(frame["FREQUENCY"] == "M") & ~frame["INDICATOR"].str.contains("_FC_")]
    frame["stem"] = frame["INDICATOR"].str.replace("_RT_PT_A_PT", "", regex=False)
    frame["date"] = _sdmx_monthly(frame["TIME_PERIOD"])
    wide = frame.pivot_table(index="date", columns="stem", values="OBS_VALUE", aggfunc="first")
    require(wide.index.is_unique, f"IMF {country}: duplicated months")
    return wide.sort_index()


def bis_series(relative: str, key_column: str) -> pd.DataFrame:
    frame = pd.read_csv(raw_path(relative))
    frame["date"] = pd.to_datetime(frame["TIME_PERIOD"], format="%Y-%m")
    wide = frame.pivot_table(index="date", columns=key_column, values="OBS_VALUE", aggfunc="first")
    return wide.sort_index()


def oecd_gdp_levels() -> pd.DataFrame:
    """OECD QNA real GDP, seasonally adjusted, national currency chain-linked volumes (USA, BRA, ARG)."""
    frame = pd.read_csv(raw_path("oecd/qna_gdp_volume_usa_bra_arg.csv"))
    frame = frame[(frame["UNIT_MEASURE"] == "XDC") & (frame["PRICE_BASE"] == "LR") & (frame["ADJUSTMENT"] == "Y")]
    frame["quarter"] = pd.PeriodIndex(frame["TIME_PERIOD"].str.replace("-Q", "Q"), freq="Q")
    wide = frame.pivot_table(index="quarter", columns="REF_AREA", values="OBS_VALUE", aggfunc="first")
    require(set(wide.columns) == {"USA", "BRA", "ARG"}, f"OECD levels: got {list(wide.columns)}")
    return wide.sort_index()


def oecd_china_growth() -> pd.Series:
    """China real GDP growth, % q/q seasonally adjusted (OECD G20 table, transformation G1)."""
    frame = pd.read_csv(raw_path("oecd/qna_g20_real_gdp_growth.csv"), low_memory=False)
    frame = frame[(frame["REF_AREA"] == "CHN") & (frame["TRANSFORMATION"] == "G1") & (frame["ADJUSTMENT"] == "Y")
                  & frame["TIME_PERIOD"].str.contains("-Q")]
    series = pd.Series(frame["OBS_VALUE"].values, index=pd.PeriodIndex(frame["TIME_PERIOD"].str.replace("-Q", "Q"), freq="Q"))
    require(series.index.is_unique, "OECD China: duplicated quarters")
    return series.sort_index().rename("CHN_growth_qq")


def ecb_euro_area_gdp() -> pd.Series:
    frame = pd.read_csv(raw_path("ecb/mna_euro_area_gdp_volume.csv"))
    index = pd.PeriodIndex(frame["TIME_PERIOD"].str.replace("-Q", "Q"), freq="Q")
    return pd.Series(frame["OBS_VALUE"].values, index=index).sort_index().rename("EA")


def bcb_series(relative: str, name: str) -> pd.Series:
    payload = json.loads(raw_path(relative).read_text(encoding="utf-8"))
    values = {pd.to_datetime(row["data"], format="%d/%m/%Y"): float(row["valor"]) for row in payload}
    return monthly_index(pd.Series(values), name)


def indec_emae_sa() -> pd.Series:
    frame = pd.read_csv(raw_path("indec/emae_desestacionalizado.csv"), parse_dates=["indice_tiempo"])
    return monthly_index(frame.set_index("indice_tiempo")["emae_desestacionalizada"], "ar_emae_sa")


def pink_sheet(columns: dict[str, str]) -> pd.DataFrame:
    """World Bank commodity prices (nominal USD). `columns` maps output name -> Pink Sheet header."""
    sheet = read_sheet("worldbank/CMO-Historical-Data-Monthly.xlsx", "Monthly Prices")
    header_row = sheet.index[sheet.iloc[:, 2].astype(str).str.strip() == "Crude oil, Brent"][0]
    headers = {str(v).strip(): c for c, v in sheet.iloc[header_row].items()}
    out = {}
    for name, header in columns.items():
        require(header in headers, f"Pink Sheet: column {header!r} not found")
        out[name] = sheet.iloc[header_row + 2:, headers[header]]
    dates = pd.to_datetime(sheet.iloc[header_row + 2:, 0].astype(str), format="%YM%m", errors="coerce")
    frame = pd.DataFrame(out).set_index(dates)
    frame = frame[frame.index.notna()].apply(pd.to_numeric, errors="coerce")
    return frame.sort_index()


def eia_brent() -> pd.Series:
    sheet = read_sheet("eia/RBRTEm_brent_monthly.xls", "Data 1")
    require("Brent" in str(sheet.iat[2, 1]), "EIA: Brent column moved")
    body = sheet.iloc[3:].dropna()
    return monthly_index(pd.Series(body[1].values, index=pd.to_datetime(body[0])), "brent_usd")


def _bcu_wide_values(relative: str, sheet_index: int, label_col: int) -> pd.DataFrame:
    sheet = read_sheet(relative, sheet_index)
    date_row = next(r for r in range(sheet.shape[0])
                    if sum(parse_month(v) is not None for v in sheet.iloc[r]) > 6)
    dates = {c: parse_month(sheet.iat[date_row, c]) for c in range(sheet.shape[1]) if parse_month(sheet.iat[date_row, c])}
    out = {}
    for row in range(date_row + 1, sheet.shape[0]):
        label = " ".join(str(sheet.iat[row, c]).strip() for c in range(1, label_col + 1)
                         if str(sheet.iat[row, c]).strip() not in ("", "nan"))
        values = pd.to_numeric(pd.Series({d: sheet.iat[row, c] for c, d in dates.items()}), errors="coerce")
        if label and values.notna().sum() > 6:
            out[label] = values
    return pd.DataFrame(out)


def exports_by_country() -> pd.DataFrame:
    """Uruguayan goods exports by destination, thousand USD, monthly (two sheets joined)."""
    new = _bcu_wide_values("bcu/exp_pais_val_exportaciones_destino.xls", 0, 1)
    old = _bcu_wide_values("bcu/exp_pais_val_exportaciones_destino.xls", 1, 1)
    return pd.concat([old, new]).sort_index()


def exports_by_ciiu() -> pd.DataFrame:
    new = _bcu_wide_values("bcu/exp_ciiu_val_exportaciones_ciiu.xls", 0, 3)
    old = _bcu_wide_values("bcu/exp_ciiu_val_exportaciones_ciiu.xls", 1, 3)
    return pd.concat([old, new]).sort_index()


def select_column(frame: pd.DataFrame, pattern: str) -> pd.Series:
    import re
    hits = [c for c in frame.columns if re.search(pattern, normalize_text(c))]
    require(len(hits) == 1, f"select_column({pattern!r}): expected one column, got {hits}")
    return frame[hits[0]]
