# Contributing to CIBERSOC

Contributions must keep the project's five invariants. CI checks them on CPython 3.12, 3.13 and 3.14.

## 1. Full coverage and strict typing

- `pytest` runs with `--cov=src/cibersoc --cov-branch --cov-fail-under=100`.
- `pyright` runs in strict mode over `src/cibersoc` and must report `0 errors, 0 warnings`.

## 2. No mocks and no monkeypatching

Tests use real objects. Do not use `unittest.mock`, `MagicMock`, `monkeypatch` or runtime attribute replacement. Pass dependencies explicitly through parameters.

## 3. No comments and no docstrings in Python

`audit_clean_code_compliance` tokenises every `.py` file and rejects comments and docstrings. Names and types carry the meaning. Explanations belong in `docs/`.

## 4. Trilingual symmetry

`src/cibersoc/i18n/catalogues/en_GB.json`, `pt.json` and `es.json` must have the same keys. The translator refuses to start if they differ. Any user-visible text is a key in all three files.

The documentation follows the same rule: `docs/en-GB`, `docs/pt` and `docs/es` each contain the four manuals listed in `audit_project_integrity`.

## 5. Plain language

Documentation and identifiers use the terms of the source texts where they apply: commune, free federation, productive association, delegate, mutual aid, technical advisory. Do not introduce a term that the texts do not use without explaining it in the manuals.

## Checks to run before a pull request

```bash
uv run pyright src/cibersoc
QT_QPA_PLATFORM=offscreen uv run pytest
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('src/cibersoc')))"
```

## Adding a principle

1. Add a `Principle` to `src/cibersoc/charter/principles.py`, with its source and the module that implements it.
2. Add the `charter.refused.<failure>` key in the three catalogues.
3. Update the table in `README.md` and the manual `01` in each language.
