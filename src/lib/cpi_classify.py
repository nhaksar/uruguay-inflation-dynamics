"""Classify CPI items into the analytical groups of Basal et al. (2016) and INE.

Groups (mutually exclusive, cover the whole basket):
- FVA: fruit, vegetables and regulated/administered prices (INE's IPC-CE VFCTA exclusions)
- CL:  tradable meat and dairy products (eggs and administered milk excluded)
- F:   other tradables (INE "IPC Transable" minus CL)
- H:   non-tradables (INE "IPC No Transable")

Base 2022 products use INE's own annex lists (methodology note, Annexes 1-3).
Base 2010 and 1997 items use the ordered rules in config/cpi_rules.yaml, which are
scored against INE's lists on base 2022 (see `score_rules_on_base2022`).
"""

from __future__ import annotations

import re

import pandas as pd
import pypdf
import yaml

from .common import CONFIG, normalize_text, raw_path, require

GROUPS = ("FVA", "CL", "F", "H")
DEFAULT_GROUP = "F"


def ine_annex_codes() -> dict[str, set[str]]:
    """Product codes from the INE note: A1 excluded (VFCTA), A2 tradable, A3 non-tradable."""
    reader = pypdf.PdfReader(raw_path("ine/nota_metodologica_ipc_subyacente_transable.pdf"))
    text = "\n".join(page.extract_text() for page in reader.pages)
    start_2, start_3 = text.find("Anexo 2"), text.find("Anexo 3")
    require(0 < start_2 < start_3, "INE note: annex headings not found")
    sections = {"A1": text[text.find("Anexo 1"):start_2], "A2": text[start_2:start_3], "A3": text[start_3:]}
    codes = {key: {c.zfill(8) for c in re.findall(r"^\s*(\d{7,8})\s", section, flags=re.M)}
             for key, section in sections.items()}
    sizes = {key: len(value) for key, value in codes.items()}
    require(sizes["A1"] >= 50 and sizes["A2"] >= 200 and sizes["A3"] >= 90, f"INE note: unexpected annex sizes {sizes}")
    return codes


def is_meat_or_dairy_2022(code: str) -> bool:
    return code.startswith("0112") or (code.startswith("0114") and not code.startswith("01148"))


def load_overrides() -> dict:
    path = CONFIG / "cpi_overrides.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def classify_base2022_official(items: pd.DataFrame) -> pd.Series:
    """Groups from INE's annexes; products missing from the annexes need an override."""
    annex = ine_annex_codes()
    overrides = load_overrides().get("base2022", {}) or {}
    groups = {}
    for code, name in items.loc[items["is_leaf"], "name"].items():
        padded = code.zfill(8)
        if padded in annex["A1"]:
            groups[code] = "FVA"
        elif padded in annex["A2"]:
            groups[code] = "CL" if is_meat_or_dairy_2022(padded) else "F"
        elif padded in annex["A3"]:
            groups[code] = "H"
        else:
            require(code in overrides, f"base 2022 product {code} ({name}) is in no INE annex and has no "
                                       "override in config/cpi_overrides.yaml")
            groups[code] = overrides[code]
    return pd.Series(groups, name="group")


def _paths(items: pd.DataFrame) -> dict[str, str]:
    paths = {}
    for item_id in items.index[items["is_leaf"]]:
        names, node = [], item_id
        while node is not None and node in items.index and node != "GENERAL":
            names.append(items.at[node, "name"])
            node = items.at[node, "parent"]
        paths[item_id] = normalize_text(" ".join(reversed(names)))
    return paths


def _rule_matches(rule: dict, code: str, name: str, path: str) -> bool:
    if "code" in rule and not any(code.startswith(prefix) for prefix in rule["code"]):
        return False
    if "name" in rule and not re.search(rule["name"], name):
        return False
    if "path" in rule and not re.search(rule["path"], path):
        return False
    if "not_name" in rule and re.search(rule["not_name"], name):
        return False
    return True


def apply_rules(items: pd.DataFrame, base: str) -> pd.DataFrame:
    """Return one row per leaf with its group and the rule (or override) that assigned it."""
    rules = yaml.safe_load((CONFIG / "cpi_rules.yaml").read_text(encoding="utf-8"))["rules"]
    overrides = {normalize_text(k): v for k, v in (load_overrides().get(base) or {}).items()}
    rows = []
    for item_id, path in _paths(items).items():
        name = normalize_text(items.at[item_id, "name"])
        code = item_id if item_id[:1].isdigit() else ""
        if name in overrides:
            group, source = overrides[name], "override"
        else:
            hit = next((i for i, rule in enumerate(rules) if _rule_matches(rule, code, name, path)), None)
            group, source = (rules[hit]["group"], f"rule_{hit:02d}") if hit is not None else (DEFAULT_GROUP, "default")
        rows.append(dict(id=item_id, name=items.at[item_id, "name"], path=path, group=group, source=source,
                         weight=items.at[item_id, "weight"]))
    result = pd.DataFrame(rows).set_index("id")
    require(set(result["group"]) <= set(GROUPS), f"{base}: invalid groups {set(result['group']) - set(GROUPS)}")
    return result


def score_rules_on_base2022(items: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare rule-based groups with INE's official base-2022 groups (weights in % of CPI)."""
    official = classify_base2022_official(items)
    ruled = apply_rules(items, "base2022")
    table = ruled.assign(official=official.reindex(ruled.index))
    confusion = (table.assign(weight=100 * table["weight"])
                 .pivot_table(index="official", columns="group", values="weight", aggfunc="sum", fill_value=0.0)
                 .round(2))
    mismatches = table[table["group"] != table["official"]]
    return confusion, mismatches
