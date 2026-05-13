---
name: nutrition-tracker
description: Create and maintain nutrition tracking files and daily summaries. Use when working with repo-local data/nutrients.yml and data/foods.yml catalogs plus root-level diary_YYYY_MM_DD.md files, or when calculating daily totals, goal progress, or progress-state summaries from food logs.
---

# Nutrition Tracker

## Overview

Use this workflow for the repository-local nutrition tracking system built around:

- `data/nutrients.yml`
- `data/foods.yml`
- `diary_YYYY_MM_DD.md`

Keep the data model simple and consistent. Nutrients define minimum goal targets, foods define nutrient content per portion, and daily diary files record what was eaten and summarize goal progress.

## Workflow

1. Define nutrients first.
2. Add foods as needed using those nutrient ids.
3. Record a day in a diary markdown file grouped by meal.
4. Calculate daily totals from the full food log.
5. Render the daily summary table with goal progress.

## Scripts

Use the repo-local helper script at `scripts/nutrition.py` for repetitive tasks.

Prefer the script over manual editing when the task is mechanical:

- `new-diary` to initialize a new daily diary file.
- `add-blood-sugar` to append a blood sugar reading and note.
- `add-meal` to add a food row to a meal section.
- `rebuild` to regenerate a diary summary from the food log.
- `summarize` to print the regenerated summary without writing.
- `add-food` to append a food definition to `data/foods.yml`.
- `add-nutrient` to append a nutrient definition to `data/nutrients.yml`.

## Blood Sugar

When a diary includes blood sugar readings:

- Place a `Blood Sugar` table directly below the date at the top of the diary.
- Keep the column order `Time`, `Reading`, `Note`.
- Make `Note` the last column.
- Record each reading as a row with the time, reading value, and optional note.

## Nutrients

Use `data/nutrients.yml` for the nutrient catalog.

Only track nutrients the user cares about. Do not assume a universal default set.
Treat `data/nutrients.yml` as an incremental catalog. Add nutrients as needed when the user starts tracking them.

Each nutrient entry should include:

- `id`
- `name`
- `category`
- `unit_of_measure`
- `min` optional

Rules:

- Treat `unit_of_measure` as canonical for that nutrient.
- Use `category` values `electrolytes`, `vitamins`, or `macros`.
- Allow `min` to be omitted only for nutrients with no target.
- Allow these unit values: `mg`, `mcg`, `g`, `IU`, `mL`, `L`, `mcg RAE`, `mcg DFE`.
- Keep units consistent between nutrients, foods, and diary summaries.
- If a nutrient is not already present, add it to `data/nutrients.yml` before or while using it in foods or diaries.
- Leave `min` unset for macros unless the user explicitly adds targets later.

## Foods

Use `data/foods.yml` for the food catalog.

Treat `data/foods.yml` as an incremental catalog. Add foods one at a time as they are encountered.

Each food entry should include:

- `name`
- `nutrients`

Guidance:

- Include the portion size in the food `name` so the record is self-describing.
- Store nutrient values as a list keyed to nutrient ids.
- Scale nutrient values from the food portion by the diary quantity when calculating daily totals.
- If a food is not already present, add it to `data/foods.yml` before or while recording the diary entry for that day.

## Diary Files

Use one Markdown file per day named `diary_YYYY_MM_DD.md` in the repository root.

Structure the file as:

1. Meal sections for the food log
2. A summary section below the log
3. A nutrient progress table in the summary section

Food log rules:

- Group entries under meal headings in this order: `breakfast`, `lunch`, `dinner`, `snack`.
- Allow multiple `snack` sections between meals when needed.
- Show food entry and quantity as rows within each meal section.
- Keep each meal table readable and compact.
- Preserve meal order in the diary even if the same meal appears more than once.

Summary table rules:

- Include a separate `Carbs` section and a `Macro Share` table.
- The `Carbs` section should include `Carbs`, `Fiber`, and `Net Carbs`.
- Also include a macro calorie-share table for `fat`, `protein`, and `net carbs` when the day has all three macro totals.
- Include a `Total` row in the macro calorie-share table with total calories and 100% share.
- Include nutrient, min, total consumed, and remaining percent in each section.
- Group summary rows by nutrient category.
- Sorting order does not matter.

## Calculation Rules

When calculating a day:

- Match diary food entries to foods by name or reference.
- Multiply nutrient values by the logged quantity.
- Sum all consumed nutrients for the day across every meal section.
- Compare totals to the nutrient's min target.
- Populate `Remaining %` as the percentage of the minimum target still left:
  - If the total is below the minimum, use `(min - total) / min * 100`.
  - If the target is satisfied, use `0%`.
- Calculate `Net Carbs` as `Carbs - Fiber` for the day.
- For the macro calorie-share table, use:
  - `fat calories = fat_g * 9`
  - `protein calories = protein_g * 4`
  - `net carb calories = net_carbs_g * 4`
  - `share = macro calories / total macro calories * 100`
- For macro percentage tables, use percent of target:
  - If a macro has only a `min`, use `total / min * 100`.
  - If a macro has neither target, omit the percentage.

Handle missing bounds sensibly:

- If `min` exists, treat progress as reaching at least that target.
- If `min` is omitted, treat progress as no target.

## Output Discipline

- Keep the schema simple.
- Do not introduce extra fields unless the user asks for them.
- Prefer deterministic, readable Markdown output for diary files.
- The repo-local YAML catalogs are the source of truth for tracked nutrients and foods.
