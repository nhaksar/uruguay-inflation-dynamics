"""Parse INE item-level CPI files (bases Mar-1997, Dec-2010, Oct-2022) into a common layout.

Each parser returns (items, indices):
- items: DataFrame indexed by item id with columns name, level, parent, weight, is_leaf
- indices: DataFrame of index levels, rows = month-start dates, columns = item ids
"""

from __future__ import annotations

import pandas as pd

from .common import ParseError, normalize_text, parse_month, read_sheet, require

GENERAL = "GENERAL"


def parse_base2022() -> tuple[pd.DataFrame, pd.DataFrame]:
    sheet = read_sheet("ine/ipc_productos_desde2022_base2022.xlsx", dtype=object)
    header_row = sheet.index[sheet.iloc[:, 0].astype(str).str.strip() == "División"]
    require(len(header_row) == 1, "base 2022: header row 'División' not found exactly once")
    header = header_row[0]
    date_columns = {
        col: parse_month(sheet.iat[header, col])
        for col in range(7, sheet.shape[1])
        if parse_month(sheet.iat[header, col]) is not None
    }
    require(len(date_columns) > 12, "base 2022: too few month columns")

    records, series = [], {}
    for row in range(header + 1, sheet.shape[0]):
        codes = [str(sheet.iat[row, col]).strip() for col in range(5)]
        codes = [code for code in codes if code not in ("", "nan", "None")]
        name = str(sheet.iat[row, 5]).strip()
        if name in ("", "nan"):
            continue
        if not codes:
            if normalize_text(name) == "general":
                item_id, level, parent = GENERAL, 0, None
            else:
                continue
        else:
            item_id = codes[-1]
            level = len(codes)
            parent = codes[-2] if len(codes) > 1 else GENERAL
        weight = pd.to_numeric(sheet.iat[row, 6], errors="coerce")
        records.append(dict(id=item_id, name=name, level=level, parent=parent, weight=weight))
        series[item_id] = {date: sheet.iat[row, col] for col, date in date_columns.items()}

    items = pd.DataFrame(records).set_index("id")
    require(items.index.is_unique, "base 2022: duplicated item codes")
    items["is_leaf"] = items["level"] == 5
    indices = pd.DataFrame(series).apply(pd.to_numeric, errors="coerce")
    indices.index = pd.DatetimeIndex(indices.index)
    return items, indices.sort_index()


def _base2010_sheet(sheet: pd.DataFrame) -> tuple[dict, dict]:
    label_row = sheet.index[sheet.iloc[:, 3].astype(str).str.contains(r"\d{4}", na=False)][0]
    sub_row = label_row + 1
    index_columns = {}
    for col in range(3, sheet.shape[1]):
        if normalize_text(sheet.iat[sub_row, col]) != "indice":
            continue
        month = parse_month(sheet.iat[label_row, col - 1])
        require(month is not None, f"base 2010: no month label left of column {col}")
        index_columns[col] = month
    records, series = {}, {}
    for row in range(sub_row + 1, sheet.shape[0]):
        code = str(sheet.iat[row, 0]).strip()
        name = str(sheet.iat[row, 1]).strip()
        if normalize_text(name) == "indice general":
            code = GENERAL
        elif not code.isdigit():
            continue
        records[code] = dict(name=name, weight=pd.to_numeric(sheet.iat[row, 2], errors="coerce"))
        series[code] = {month: sheet.iat[row, col] for col, month in index_columns.items()}
    return records, series


def parse_base2010() -> tuple[pd.DataFrame, pd.DataFrame]:
    records, series = {}, {}
    for sheet_number in range(3):
        sheet = read_sheet("ine/ipc_productos_2011_2022_base2010.xls", sheet_number, dtype=object)
        sheet_records, sheet_series = _base2010_sheet(sheet)
        records.update(sheet_records)
        for code, values in sheet_series.items():
            series.setdefault(code, {}).update(values)
    items = pd.DataFrame.from_dict(records, orient="index")
    lengths = {2: 1, 3: 2, 4: 3, 5: 4, 8: 5}
    items["level"] = [0 if code == GENERAL else lengths.get(len(code)) for code in items.index]
    require(items["level"].notna().all(), "base 2010: unexpected code lengths")
    parent_length = {1: None, 2: 2, 3: 3, 4: 4, 5: 5}
    items["parent"] = [
        None if level == 0 else GENERAL if level == 1 else code[: parent_length[level]]
        for code, level in items["level"].items()
    ]
    items["is_leaf"] = items["level"] == 5
    indices = pd.DataFrame(series).apply(pd.to_numeric, errors="coerce")
    indices.index = pd.DatetimeIndex(indices.index)
    return items, indices.sort_index()


def parse_base1997() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Articles have no codes or weights; hierarchy is encoded by leading spaces in the name."""
    sheet = read_sheet("ine/ipc_articulos_1997_2010_base1997.xls", dtype=object)
    header = sheet.index[sheet.iloc[:, 0].astype(str).str.startswith("Rubros")][0]
    date_columns = {
        col: parse_month(sheet.iat[header, col])
        for col in range(1, sheet.shape[1])
        if parse_month(sheet.iat[header, col]) is not None
    }
    records, series, stack = [], {}, []
    for row in range(header + 1, sheet.shape[0]):
        raw_name = sheet.iat[row, 0]
        if not isinstance(raw_name, str) or not raw_name.strip():
            continue
        values = pd.to_numeric(pd.Series([sheet.iat[row, c] for c in date_columns]), errors="coerce")
        if values.notna().sum() == 0:
            continue
        indent = len(raw_name) - len(raw_name.lstrip(" "))
        name = raw_name.strip()
        if normalize_text(name) == "indice general":
            item_id, parent, indent = GENERAL, None, -1
        else:
            item_id = f"b97_{row:04d}"
            if indent == 0:
                parent = None  # rubro/agrupación rows: same indent, not used in aggregation
            else:
                while stack and stack[-1][1] >= indent:
                    stack.pop()
                parent = stack[-1][0] if stack and stack[-1][1] > 0 else GENERAL
        records.append(dict(id=item_id, name=name, level=indent, parent=parent))
        series[item_id] = dict(zip(date_columns.values(), values.tolist()))
        if indent > 0:
            stack.append((item_id, indent))
        elif indent == 0:
            stack = []
    items = pd.DataFrame(records).set_index("id")
    require(items.index.is_unique, "base 1997: duplicated ids")
    child_counts = items["parent"].value_counts()
    items["is_leaf"] = (items["level"] > 0) & ~items.index.isin(child_counts.index)
    items["weight"] = float("nan")
    indices = pd.DataFrame(series)
    indices.index = pd.DatetimeIndex(indices.index)
    if indices.index.has_duplicates:
        raise ParseError("base 1997: duplicated month columns")
    return items, indices.sort_index()
