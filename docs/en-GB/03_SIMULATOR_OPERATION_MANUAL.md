# 3. Operation Manual

## 3.1 Install

```bash
uv sync --all-extras --all-groups
```

Python 3.12, 3.13 or 3.14 is required.

## 3.2 Run the demonstration

```bash
uv run cibersoc-sim --locale en-GB
```

The command builds a federation of four communes and one productive association with 320 synthetic citizens, runs the demonstration and prints the log. The log shows, in order:

1. an agreement on the regional federation, where one commune objects and then consents after an amendment, one unit resolves with exemptions after a persistent objection, and the productive association records a reservation;
2. delegates drawn by lot for a commune and for the productive association, with the proof verified;
3. the recall of one delegate and the completion of the cycle;
4. the reinstatement of the productive association's delegate at the prior income;
5. learning recorded in the open register;
6. a communal defence commitment, and a mutual-aid commitment to another commune;
7. an arbitral award after one objection and an amendment;
8. a technical advisory report on a plan;
9. the equal distribution of surplus among members;
10. two explicit refusals: a count of ballots, and a federation trying to command a unit.

The figures are illustrative inputs.

## 3.3 Languages

`--locale` accepts `en-GB`, `pt` or `es`. The report and the log are translated. The refusal reasons are in English.

## 3.4 Verify the code

```bash
uv run pyright src/cibersoc
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('src/cibersoc')))"
```

The first command type-checks the package. The second confirms that the source has no comments and no docstrings.

## 3.5 Run the tests

```bash
QT_QPA_PLATFORM=offscreen uv run pytest
```

The suite covers every module with real objects, without mocks. The command passes only when coverage is 100% for lines and branches.

## 3.6 Integrity check

`audit_project_integrity` checks that the required files exist and are not empty, including the four manuals in each language.

## 3.7 Desktop window

```bash
uv run cibersoc-ui
```

The window opens in en-GB and runs the demonstration at start-up. It needs a display; on a headless machine set `QT_QPA_PLATFORM=offscreen` to render it without one.
