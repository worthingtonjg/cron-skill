#!/usr/bin/env python3
"""Nutrition tracker helper commands for this repository.

This script intentionally supports only the repo's simple YAML and Markdown
shapes. It is dependency-free and meant to keep day-to-day edits deterministic.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


ROOT = Path(__file__).resolve().parents[1]
FOODS_PATH = ROOT / "data" / "foods.yml"
NUTRIENTS_PATH = ROOT / "data" / "nutrients.yml"
DIARY_TEMPLATE = "diary_{date}.md"

NUM_RE = re.compile(r"^-?\d+(?:\.\d+)?$")

MEAL_ORDER = ["breakfast", "lunch", "dinner", "snack"]
CATEGORY_ORDER = ["electrolytes", "vitamins", "macros"]
SUMMARY_SECTION_ORDER = ["electrolytes", "vitamins", "carbs"]
MACRO_ORDER = ["fat", "protein", "net_carbs"]
CARB_ORDER = ["carbs", "fiber", "net_carbs"]


@dataclass
class BloodSugarEntry:
    time: str
    reading: str
    note: str = ""


@dataclass
class MealSection:
    heading: str
    rows: List[Tuple[str, str]]


@dataclass
class DiaryDoc:
    date: str
    blood_sugar: List[BloodSugarEntry]
    sections: List[MealSection]


def parse_scalar(value: str):
    value = value.strip()
    if NUM_RE.match(value):
        number = float(value)
        if number.is_integer():
            return int(number)
        return number
    return value


def format_number(value, digits: int = 2) -> str:
    if value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if abs(value - round(value)) < 10 ** (-(digits + 1)):
            return str(int(round(value)))
        text = f"{value:.{digits}f}"
        return text.rstrip("0").rstrip(".")
    return str(value)


def fmt_amount(value, unit: str) -> str:
    return f"{format_number(value)} {unit}".strip()


def fmt_percent(value: float) -> str:
    return f"{value:.1f}%"


def load_lines(path: Path) -> List[str]:
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").splitlines()


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def parse_nutrients_yaml(lines: Sequence[str]) -> List[dict]:
    entries: List[dict] = []
    current: Optional[dict] = None
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- "):
            if current is not None:
                entries.append(current)
            current = {}
            key, value = stripped[2:].split(":", 1)
            current[key.strip()] = parse_scalar(value.strip())
            continue
        if current is None:
            continue
        key, value = stripped.split(":", 1)
        current[key.strip()] = parse_scalar(value.strip())
    if current is not None:
        entries.append(current)
    return entries


def render_nutrients_yaml(entries: Sequence[dict]) -> str:
    lines: List[str] = []
    for idx, entry in enumerate(entries):
        if idx:
            lines.append("")
        lines.append(f"- id: {entry['id']}")
        lines.append(f"  name: {entry['name']}")
        lines.append(f"  category: {entry['category']}")
        lines.append(f"  unit_of_measure: {entry['unit_of_measure']}")
        if entry.get("min") is not None:
            lines.append(f"  min: {format_number(entry['min'])}")
    return "\n".join(lines) + "\n"


def parse_foods_yaml(lines: Sequence[str]) -> List[dict]:
    entries: List[dict] = []
    current_food: Optional[dict] = None
    current_nutrient: Optional[dict] = None
    in_nutrients = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("- name:"):
            if current_food is not None:
                entries.append(current_food)
            current_food = {"nutrients": []}
            current_nutrient = None
            in_nutrients = False
            current_food["name"] = stripped.split(":", 1)[1].strip()
            continue
        if current_food is None:
            continue
        if stripped == "nutrients:":
            in_nutrients = True
            continue
        if in_nutrients and stripped.startswith("- nutrient_id:"):
            current_nutrient = {}
            current_food["nutrients"].append(current_nutrient)
            current_nutrient["nutrient_id"] = stripped.split(":", 1)[1].strip()
            continue
        if in_nutrients and current_nutrient is not None and stripped.startswith("amount:"):
            current_nutrient["amount"] = parse_scalar(stripped.split(":", 1)[1].strip())
    if current_food is not None:
        entries.append(current_food)
    return entries


def render_foods_yaml(entries: Sequence[dict]) -> str:
    lines: List[str] = []
    for idx, entry in enumerate(entries):
        if idx:
            lines.append("")
        lines.append(f"- name: {entry['name']}")
        lines.append("  nutrients:")
        for nutrient in entry["nutrients"]:
            lines.append(f"    - nutrient_id: {nutrient['nutrient_id']}")
            lines.append(f"      amount: {format_number(nutrient['amount'])}")
    return "\n".join(lines) + "\n"


def load_nutrients() -> List[dict]:
    return parse_nutrients_yaml(load_lines(NUTRIENTS_PATH))


def load_foods() -> List[dict]:
    return parse_foods_yaml(load_lines(FOODS_PATH))


def food_lookup() -> Dict[str, dict]:
    return {food["name"]: food for food in load_foods()}


def nutrient_lookup() -> Dict[str, dict]:
    return {item["id"]: item for item in load_nutrients()}


def diary_path(date: str) -> Path:
    return ROOT / DIARY_TEMPLATE.format(date=date.replace("-", "_"))


def parse_diary(path: Path) -> DiaryDoc:
    lines = load_lines(path)
    if not lines:
        raise FileNotFoundError(path)
    date = lines[0].lstrip("#").strip()
    blood_sugar: List[BloodSugarEntry] = []
    sections: List[MealSection] = []
    i = 1
    while i < len(lines):
        line = lines[i].strip()
        if line == "## Summary":
            break
        if line.startswith("## "):
            heading = line[3:].strip()
            i += 1
            while i < len(lines) and not lines[i].strip():
                i += 1
            if heading.lower() == "blood sugar":
                i = _parse_blood_sugar_section(lines, i, blood_sugar)
                continue
            rows, i = _parse_meal_section(lines, i)
            sections.append(MealSection(heading=heading, rows=rows))
            continue
        i += 1
    return DiaryDoc(date=date, blood_sugar=blood_sugar, sections=sections)


def _parse_blood_sugar_section(lines: Sequence[str], i: int, output: List[BloodSugarEntry]) -> int:
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].strip().startswith("|"):
        i += 2
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("## "):
            break
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            while len(cells) < 3:
                cells.append("")
            output.append(BloodSugarEntry(time=cells[0], reading=cells[1], note=cells[2]))
        i += 1
    return i


def _parse_meal_section(lines: Sequence[str], i: int) -> Tuple[List[Tuple[str, str]], int]:
    rows: List[Tuple[str, str]] = []
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i < len(lines) and lines[i].strip().startswith("|"):
        i += 2
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("## "):
            break
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            while len(cells) < 2:
                cells.append("")
            rows.append((cells[0], cells[1]))
        i += 1
    return rows, i


def render_diary(doc: DiaryDoc, nutrients: Sequence[dict], foods: Sequence[dict]) -> str:
    sections: List[str] = [f"# {doc.date}", ""]

    if doc.blood_sugar:
        sections.extend(render_blood_sugar_section(doc.blood_sugar))

    for meal in ordered_meal_sections(doc.sections):
        sections.extend(render_meal_section(meal))

    sections.extend(render_summary_section(doc.sections, nutrients, foods))
    return "\n".join(sections).rstrip() + "\n"


def render_blood_sugar_section(entries: Sequence[BloodSugarEntry]) -> List[str]:
    lines = ["## Blood Sugar", "", "| Time | Reading | Note |", "| --- | ---: | --- |"]
    for entry in entries:
        lines.append(f"| {entry.time} | {entry.reading} | {entry.note} |")
    lines.append("")
    return lines


def render_meal_section(section: MealSection) -> List[str]:
    lines = [f"## {section.heading}", "", "| Food | Quantity |", "| --- | ---: |"]
    for food, quantity in section.rows:
        lines.append(f"| {food} | {quantity} |")
    lines.append("")
    return lines


def ordered_meal_sections(sections: Sequence[MealSection]) -> List[MealSection]:
    buckets = {name: [] for name in MEAL_ORDER}
    extras: List[MealSection] = []
    for section in sections:
        key = section.heading.lower()
        if key in buckets:
            buckets[key].append(section)
        else:
            extras.append(section)
    ordered: List[MealSection] = []
    for name in MEAL_ORDER:
        ordered.extend(buckets[name])
    ordered.extend(extras)
    return ordered


def section_rank(heading: str) -> int:
    key = heading.lower()
    if key in MEAL_ORDER:
        return MEAL_ORDER.index(key)
    return len(MEAL_ORDER)


def add_or_append_meal_section(doc: DiaryDoc, meal: str, food: str, quantity: str, new_section: bool = False) -> None:
    meal_title = meal.strip().capitalize()
    if new_section or meal_title.lower() not in [section.heading.lower() for section in doc.sections]:
        insert_idx = len(doc.sections)
        rank = section_rank(meal_title)
        for idx, section in enumerate(doc.sections):
            if section.heading.lower() == "summary":
                insert_idx = idx
                break
            if section_rank(section.heading) > rank:
                insert_idx = idx
                break
        doc.sections.insert(insert_idx, MealSection(heading=meal_title, rows=[(food, quantity)]))
        return

    if meal_title.lower() == "snack":
        for section in reversed(doc.sections):
            if section.heading.lower() == "snack":
                section.rows.append((food, quantity))
                return

    for section in doc.sections:
        if section.heading.lower() == meal_title.lower():
            section.rows.append((food, quantity))
            return

    doc.sections.append(MealSection(heading=meal_title, rows=[(food, quantity)]))


def add_blood_sugar_entry(doc: DiaryDoc, time: str, reading: str, note: str) -> None:
    doc.blood_sugar.append(BloodSugarEntry(time=time, reading=reading, note=note))


def write_diary(doc: DiaryDoc, path: Path) -> None:
    write_text(path, render_diary(doc, load_nutrients(), load_foods()))


def summarize_diary(doc: DiaryDoc) -> str:
    return render_summary_section(doc.sections, load_nutrients(), load_foods())


def parse_quantity(text: str) -> float:
    return float(text)


def build_totals(sections: Sequence[MealSection], foods: Sequence[dict]) -> Dict[str, float]:
    lookup = {food["name"]: food for food in foods}
    totals: Dict[str, float] = {}
    for section in sections:
        for food_name, qty_text in section.rows:
            if food_name not in lookup:
                raise KeyError(f"Food not found in catalog: {food_name}")
            quantity = parse_quantity(qty_text)
            for nutrient in lookup[food_name]["nutrients"]:
                nid = nutrient["nutrient_id"]
                totals[nid] = totals.get(nid, 0.0) + float(nutrient["amount"]) * quantity
    totals["net_carbs"] = totals.get("carbs", 0.0) - totals.get("fiber", 0.0)
    return totals


def remaining_percent(total: float, min_value) -> str:
    if min_value is None:
        return ""
    min_float = float(min_value)
    if min_float == 0:
        return "0.0%"
    if total < min_float:
        return fmt_percent((min_float - total) / min_float * 100)
    return "0.0%"


def render_summary_section(sections: Sequence[MealSection], nutrients: Sequence[dict], foods: Sequence[dict]) -> List[str]:
    totals = build_totals(sections, foods)
    nutrient_map = {item["id"]: item for item in nutrients}

    rendered: List[str] = ["## Summary"]
    for category in SUMMARY_SECTION_ORDER:
        if category == "electrolytes":
            rendered.append("### Electrolytes")
            category_items = [item for item in nutrients if item["category"] == category]
            row_ids = [item["id"] for item in category_items]
        elif category == "vitamins":
            rendered.append("### Vitamins")
            category_items = [item for item in nutrients if item["category"] == category]
            row_ids = [item["id"] for item in category_items]
        elif category == "carbs":
            rendered.append("### Carbs")
            row_ids = CARB_ORDER
        else:
            continue
        rendered.append("")
        rendered.append("| Nutrient | Min | Total Consumed | Remaining % |")
        rendered.append("| --- | ---: | ---: | ---: |")
        for nid in row_ids:
            if nid == "net_carbs":
                name = "Net Carbs"
                unit = "g"
                min_value = None
                total = totals.get("net_carbs", 0.0)
            else:
                item = nutrient_map[nid]
                name = item["name"]
                unit = item["unit_of_measure"]
                min_value = item.get("min")
                total = totals.get(nid, 0.0)
            min_text = fmt_amount(min_value, unit) if min_value is not None else ""
            total_text = fmt_amount(total, unit)
            remaining_text = remaining_percent(total, min_value)
            rendered.append(f"| {name} | {min_text} | {total_text} | {remaining_text} |")
        rendered.append("")

    fat = totals.get("fat", 0.0)
    protein = totals.get("protein", 0.0)
    net_carbs = totals.get("net_carbs", 0.0)
    if any(value != 0 for value in (fat, protein, net_carbs)) or True:
        fat_cal = fat * 9
        protein_cal = protein * 4
        net_cal = net_carbs * 4
        total_cal = fat_cal + protein_cal + net_cal
        rendered.append("### Macro Share")
        rendered.append("")
        rendered.append("| Macro | Grams | Calories | Share |")
        rendered.append("| --- | ---: | ---: | ---: |")
        if total_cal == 0:
            rendered.append("| Fat | 0 g | 0.00 kcal | 0.0% |")
            rendered.append("| Protein | 0 g | 0.00 kcal | 0.0% |")
            rendered.append("| Net Carbs | 0 g | 0.00 kcal | 0.0% |")
            rendered.append("| Total |  | 0.00 kcal | 100.0% |")
        else:
            rendered.append(
                f"| Fat | {format_number(fat)} g | {fat_cal:.2f} kcal | {fat_cal / total_cal * 100:.1f}% |"
            )
            rendered.append(
                f"| Protein | {format_number(protein)} g | {protein_cal:.2f} kcal | {protein_cal / total_cal * 100:.1f}% |"
            )
            rendered.append(
                f"| Net Carbs | {format_number(net_carbs)} g | {net_cal:.2f} kcal | {net_cal / total_cal * 100:.1f}% |"
            )
            rendered.append(f"| Total |  | {total_cal:.2f} kcal | 100.0% |")
    return rendered


def append_food(path: Path, name: str, nutrient_pairs: Sequence[str]) -> None:
    foods = load_foods()
    if any(food["name"] == name for food in foods):
        raise SystemExit(f"Food already exists: {name}")
    nutrients = []
    for pair in nutrient_pairs:
        nid, amount = pair.split("=", 1)
        nutrients.append({"nutrient_id": nid, "amount": parse_scalar(amount)})
    foods.append({"name": name, "nutrients": nutrients})
    write_text(path, render_foods_yaml(foods))


def append_nutrient(path: Path, args: argparse.Namespace) -> None:
    nutrients = load_nutrients()
    if any(item["id"] == args.id for item in nutrients):
        raise SystemExit(f"Nutrient already exists: {args.id}")
    entry = {
        "id": args.id,
        "name": args.name,
        "category": args.category,
        "unit_of_measure": args.unit_of_measure,
    }
    if args.min is not None:
        entry["min"] = parse_scalar(args.min)
    nutrients.append(entry)
    write_text(path, render_nutrients_yaml(nutrients))


def cmd_new_diary(args: argparse.Namespace) -> None:
    path = diary_path(args.date)
    if path.exists() and not args.force:
        raise SystemExit(f"Diary already exists: {path.name}")
    doc = DiaryDoc(date=args.date, blood_sugar=[], sections=[])
    if args.empty_blood_sugar:
        doc.blood_sugar = []
    write_diary(doc, path)


def cmd_add_blood_sugar(args: argparse.Namespace) -> None:
    path = diary_path(args.date)
    doc = parse_diary(path) if path.exists() else DiaryDoc(date=args.date, blood_sugar=[], sections=[])
    add_blood_sugar_entry(doc, args.time, args.reading, args.note or "")
    write_diary(doc, path)


def cmd_add_meal(args: argparse.Namespace) -> None:
    path = diary_path(args.date)
    doc = parse_diary(path) if path.exists() else DiaryDoc(date=args.date, blood_sugar=[], sections=[])
    add_or_append_meal_section(doc, args.meal, args.food, args.quantity, new_section=args.new_section)
    write_diary(doc, path)


def cmd_rebuild(args: argparse.Namespace) -> None:
    path = diary_path(args.date)
    doc = parse_diary(path)
    write_diary(doc, path)


def cmd_summarize(args: argparse.Namespace) -> None:
    path = diary_path(args.date)
    doc = parse_diary(path)
    text = "\n".join(render_summary_section(doc.sections, load_nutrients(), load_foods()))
    sys.stdout.write(text + "\n")


def cmd_add_food(args: argparse.Namespace) -> None:
    append_food(FOODS_PATH, args.name, args.nutrient)


def cmd_add_nutrient(args: argparse.Namespace) -> None:
    append_nutrient(NUTRIENTS_PATH, args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Nutrition tracker helper")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("new-diary", help="Create a new diary skeleton")
    p.add_argument("--date", required=True, help="Date in YYYY-MM-DD")
    p.add_argument("--force", action="store_true", help="Overwrite an existing file")
    p.add_argument("--empty-blood-sugar", action="store_true", help="Keep blood sugar section empty")
    p.set_defaults(func=cmd_new_diary)

    p = sub.add_parser("add-blood-sugar", help="Add a blood sugar reading to a diary")
    p.add_argument("--date", required=True, help="Date in YYYY-MM-DD")
    p.add_argument("--time", required=True, help="Reading time, e.g. 08:55")
    p.add_argument("--reading", required=True, help="Reading value")
    p.add_argument("--note", default="", help="Optional note")
    p.set_defaults(func=cmd_add_blood_sugar)

    p = sub.add_parser("add-meal", help="Add a food row to a diary meal section")
    p.add_argument("--date", required=True, help="Date in YYYY-MM-DD")
    p.add_argument("--meal", required=True, help="Meal name: breakfast, lunch, dinner, snack")
    p.add_argument("--food", required=True, help="Food name from data/foods.yml")
    p.add_argument("--quantity", required=True, help="Quantity to log")
    p.add_argument("--new-section", action="store_true", help="Create a new meal section even if one exists")
    p.set_defaults(func=cmd_add_meal)

    p = sub.add_parser("rebuild", help="Rewrite a diary with regenerated summary tables")
    p.add_argument("--date", required=True, help="Date in YYYY-MM-DD")
    p.set_defaults(func=cmd_rebuild)

    p = sub.add_parser("summarize", help="Print regenerated summary tables for a diary")
    p.add_argument("--date", required=True, help="Date in YYYY-MM-DD")
    p.set_defaults(func=cmd_summarize)

    p = sub.add_parser("add-food", help="Append a food to data/foods.yml")
    p.add_argument("--name", required=True, help="Food name, including portion size")
    p.add_argument(
        "--nutrient",
        action="append",
        default=[],
        help="Nutrient in the form nutrient_id=amount; repeat for each nutrient",
    )
    p.set_defaults(func=cmd_add_food)

    p = sub.add_parser("add-nutrient", help="Append a nutrient to data/nutrients.yml")
    p.add_argument("--id", required=True, help="Nutrient id")
    p.add_argument("--name", required=True, help="Display name")
    p.add_argument("--category", required=True, choices=CATEGORY_ORDER, help="Nutrient category")
    p.add_argument("--unit-of-measure", dest="unit_of_measure", required=True, help="Canonical unit")
    p.add_argument("--min", default=None, help="Optional minimum")
    p.set_defaults(func=cmd_add_nutrient)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
