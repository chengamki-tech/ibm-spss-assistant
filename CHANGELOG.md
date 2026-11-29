# Changelog

## 1.2.0 — Unreleased

- Zero-install connection: `.mcp.json` and README use `uvx --from git+...` so Claude
  Code/Desktop, Cursor and Codex connect without cloning or `pip install`.
- Auto-detect standard IBM SPSS Statistics installs (newest first) when neither
  `SPSS_PYTHON` nor `SPSS_HOME` is set; disable with `SPSS_AUTODETECT=0`.
- `spss-mcp --doctor` reports which SPSS Python is used and whether `import spss` works;
  `spss_status` shows the connected interpreter. Added `spss-mcp --version`.

- SPSS command errors no longer kill the worker: the dataset stays loaded and the
  error includes SPSS's own messages. Only timeouts/crashes/protocol errors reset it.
- One syntax module (`spss_mcp/syntax.py`) now backs both the quick tools and
  `spss_run_analysis`, so they can no longer drift apart.
- Fix invalid generated syntax: ROC `/CRITERIA` and `/PRINT`, COXREG `/PRINT` and
  `/PLOT HAZARD`, TREE `/TREE` and `/GROWTHLIMIT`, TWOSTEP `/PRINT` (and `FIXED=n`
  when `n_clusters` is given, no fixed save-variable name), DISCRIMINANT group range,
  OUTPUT EXPORT (`/DOC`, `IMAGEROOT` instead of the non-existent `IMAGFILE`/`WIDTH`).
- Ordinal logistic in `spss_run_analysis` no longer ignores `covariates`; binary
  logistic now adds `factors` to the model as `/CATEGORICAL`.
- `spss_means_compare` now outputs the ANOVA table it advertised; Explore without a
  group omits group-only subcommands; Wilcoxon/Friedman variable counts are checked.
- New `html`/`txt` export from the session's captured output (works headless);
  added `xlsx`; `spss_clear_output` also clears the captured log.

## 1.1.0 — Unreleased

- Local stdio tool discovery works independently of SPSS installation.
- Isolate SPSS in a persistent worker with bounded waits, cleanup and no automatic
  execution retries; remove in-process native imports and COM fallback.
- Validate tool schemas, variables/methods, quoted labels and absolute paths;
  optional environment-based file root and raw syntax disable switch.
- Surface failures through MCP isError, preserve UTF-8 and serialize dataset calls.
- Require explicit binary/ordinal logistic choice. Delimited imports now require
  explicit schema via raw syntax; reject overwrites in structured save/export.
- Add pytest engine mocks, real stdio SDK tests, portable packaging/dev extras,
  Ubuntu/Windows Python 3.10–3.12 CI, client setup and contribution guidance.
- Preserve MIT license with chengamki-tech contributors copyright.

## 1.0.0

- Initial SPSS skills, statistical reference guides and MCP tool catalog.
