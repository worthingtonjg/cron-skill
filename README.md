# cron-skill

Nutrition tracking helpers and diary files for Codex.

## Install the skill

If you want to install the repository-local skill copy into your Codex skills directory, run:

```powershell
.\scripts\install-nutrition-tracker-skill.ps1
```

To reinstall from the repo copy, pass `-Force`:

```powershell
.\scripts\install-nutrition-tracker-skill.ps1 -Force
```

The source copy lives at `.codex/skills/nutrition-tracker/SKILL.md`.

By default the installer copies it to `$env:CODEX_HOME\skills\nutrition-tracker`, or to `%USERPROFILE%\.codex\skills\nutrition-tracker` if `CODEX_HOME` is not set.
