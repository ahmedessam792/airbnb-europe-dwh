---
title: Documentation Screenshots
tags:
  - screenshots
  - docs
date: 2026-07-09
---

# Documentation Screenshots

Supporting imagery for the files in [`docs/`](../). Power BI report and schema screenshots belong
in [`powerbi/images/`](../../powerbi/images/) instead — this folder is for everything else
(SQL Server Management Studio, quality-check output, pipeline runs).

## Naming convention

```
<nn>_<snake_case_subject>.png
```

- `nn` — two-digit ordinal, so the folder sorts in reading order.
- Subject — lowercase, underscores, no spaces, no dates.

Examples:

```
01_ssms_object_explorer.png
02_quality_checks_passing.png
03_pipeline_run_output.png
```

## Guidance

- PNG only. Screenshots of text must stay legible when a reviewer zooms.
- Crop to the region that matters — a full 4K desktop capture wastes the reader's attention.
- Redact any server name, username, or path that is not `localhost\SQLEXPRESS`.
- Keep each file under ~1 MB.

> [!NOTE]
> This folder is tracked via `.gitkeep`. No doc currently embeds an image from here — add the
> markdown link in the relevant doc at the same time as the PNG, otherwise the file is dead weight.
