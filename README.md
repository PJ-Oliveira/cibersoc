# CIBERSOC — Federation by Consent, Task and Refusal of the Vote

![CI](https://github.com/PJ-Oliveira/cibersoc/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue)
![Coverage](https://img.shields.io/badge/coverage-100%25%20stmt%20%2B%20branch-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

CIBERSOC is a software model of a federated organisation. It follows the principles of Mikhail Bakunin as presented in *Selected Works of Mikhail Bakunin: Technical Authority and Federalized Organization* (1866–1873): free federation of communes, consent instead of the vote, delegates who are drawn by lot and revocable, and competence that is legitimate within its field but never imposes itself.

The model makes these principles executable and testable. It does not claim that a real society would behave as the model does, and it does not measure any outcome.

## What the model refuses

The text refuses every authority that one person exercises over another. The model encodes twelve refusals. Each is listed in [`src/cibersoc/charter/principles.py`](src/cibersoc/charter/principles.py) together with the modules that implement it.

| ID | Refused | Implemented by |
| :--- | :--- | :--- |
| P01 | Authority over others | `federation.refusals`, `federation.network` |
| P02 | Top-down command | `federation.network`, `federation.agreements` |
| P03 | Compulsory adhesion or secession | `federation.network`, `federation.agreements` |
| P04 | Representation without mandate | `federation.mandate`, `lottery.rotation` |
| P05 | Voting: ballots, tallies, majorities, referendums | `federation.assembly`, `federation.refusals` |
| P06 | Privileged technical class | `federation.competence`, `knowledge.consequences`, `knowledge.education` |
| P07 | Standing army and police | `federation.defence` |
| P08 | Coercive judiciary | `federation.arbitration` |
| P09 | Executive hierarchy in production | `economy.productive_association` |
| P10 | Competence gate for participation | `knowledge.education` |
| P11 | Privilege of office | `economy.delegate_protection`, `lottery.rotation` |
| P12 | Compulsory association | `federation.network` |

Purely hierarchical office, the state, and the representative body that stands in for the people are refused as well. They are the subject of P01, P02 and P04.

## What the model admits

Competence is not refused. The shoemaker is heard on boots, and the engineer on a canal or a railway. The engineer of a bridge has more right to be heard on the bridge than an elected politician who lacks that competence. Competence gives the right to be heard; it never gives the right to command. The model admits competence on these terms:

- it is entrusted by an assembly that consents in full, without exemptions;
- it covers one task and one limited term;
- its opinions are heard only by the participants of that task, and bind no one;
- it can be recalled by the assembly that entrusted it;
- the assembly keeps the right of critique and control over every technical act.

Within those terms, the model also provides:

- **Autonomous communes** as the basic unit. Their assemblies decide by consent.
- **Free federations** that are adhered to voluntarily and can be left at any time. A federation may propose an agreement; it cannot command a unit.
- **Decisions by consent.** An objection returns the proposal for amendment. After the limit of rounds, the objecting members are exempt and are not coerced.
- **Delegates drawn by lot** among volunteers, with a mandate of one cycle and a written instruction. A delegate can be recalled, and cannot be drawn again during a cooldown.
- **Productive associations** that hold their means of work in common. Surplus is shared in equal parts per member, with the remainder carried over. A delegate's income is protected: it returns to the prior level, indexed to prices, with no premium.
- **Justice** settled by a panel drawn by lot and admitted only with the consent of both parties. An award requires the consent of the whole panel; otherwise the case returns to the parties.
- **Communal defence** made of volunteers, with no ranks and no standing force.
- **Open learning**, never a condition for taking part.
- **Technical reports** that inform decisions. They are labelled advisory and are never binding.

## Quick start

Requires Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --all-extras --all-groups
uv run cibersoc-sim --locale pt
```

`--locale` accepts `en-GB`, `pt` or `es`. The command prints the full demonstration and every refusal, translated.

To open the desktop window:

```bash
uv run cibersoc-ui
```

The window shows the same demonstration in six tabs: federation, agreements, mandates, association and consequences, justice and defence, and charter and log.

## Verification

```bash
uv run pytest
uv run pyright
```

The test suite uses real objects and no mocks, and it requires 100% line and branch coverage; the run fails below that. On a machine without a display, set `QT_QPA_PLATFORM=offscreen`.

Two project audits check the source and the repository:

```bash
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('.').resolve()))"
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_project_integrity as a; print(a(Path('.').resolve()))"
```

The first confirms that the Python source has no comments and no docstrings. The second confirms that required files exist and that the manuals are present in all three locales.

## Layout

```
src/cibersoc/
  application/   FederationWorkspace and the demonstration (no Qt)
  charter/       the twelve refusals
  economy/       productive association ledger and delegate protection
  federation/    assemblies, mandates, competence, network, agreements, arbitration, defence
  i18n/          localisation catalogues (en-GB, pt, es) and translator
  knowledge/     sparse matrices, advisory technical report, open learning
  lottery/       commit–reveal beacon, DRBG, Merkle proofs, quotas, draws, rotation
  audit.py       clean-code and project-integrity checks
  cli.py         command-line report
  ui/            desktop window, theme, icons, widgets
tests/           test suite (no mocks)
docs/            manuals in en-GB, pt and es; the project page in docs/site
```

## Documentation

- [`docs/en-GB`](docs/en-GB), [`docs/pt`](docs/pt) and [`docs/es`](docs/es) hold the manuals: theoretical foundations, the interface, operation and the contributor guide.
- [`docs/site`](docs/site) holds the project page in the same three languages.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) describes the rules for changes.

## Limits of this model

- The model does not compare regimes and does not predict outcomes.
- The technical figures in the demonstration are illustrative inputs, not empirical estimates.
- The anthology does not give a complete set of institutions. Where its texts are transitional or contradictory, the model follows the refusal of voting and of authority over others. The tension between the cover's "revocable delegates" and the transitional "elected" wording is noted in the manuals.
- Some internal validation errors are still in English. They are for developers and do not appear in the interface.

## Licence

MIT. See [LICENSE](LICENSE).
