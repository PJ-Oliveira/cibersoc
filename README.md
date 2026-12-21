# CIBERSOC — Federation by Consent, Lot and Refusal of the Vote

CIBERSOC is a research model of a federated organisation built on the principles of Mikhail Bakunin's texts collected in *Selected Works of Mikhail Bakunin: Technical Authority and Federalized Organization* (1866–1873), in particular *On Representative Government and Universal Suffrage*, *The Illusion of Universal Suffrage*, the *Revolutionary Catechism* and *Statism and Anarchy*.

It is a software model, not a claim about how any real society behaves. It makes the principles executable and testable, and it does not measure any outcome.

## Status

- The CLI (`cibersoc-sim`) runs the full demonstration and prints a trilingual report.
- The core domain (lottery, federation, charter, economy, knowledge) is implemented and type-checked.
- The desktop window (`cibersoc-ui`) shows the same demonstration in six tabs, in en-GB, pt or es.
- The test suite covers every module with real objects and no mocks; the 100% line and branch coverage gate passes.
- The documentation in `docs/` is being rewritten to match this model.

## Principles

Authority over another person is refused. Competence is not: the shoemaker and the engineer are legitimate guides within their field, consulted freely, but they may not impose themselves. Competence is entrusted by an assembly in full consent, for one task and a limited term, and it can be recalled, with the right of critique and control kept by the assembly. Purely hierarchical office, the state, and a privileged technical class are refused. The model encodes twelve refused principles; each is listed in `src/cibersoc/charter/principles.py` with the module that implements it.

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

## What replaces what

- **Autonomous communes** are the basic unit. Their assemblies decide by consent.
- **Free federations** are adhered to voluntarily and can be left at any time. A federation can propose an agreement; it cannot command a unit.
- **Decisions** are reached by consent. An objection returns the proposal for amendment. After the limit of rounds, the objecting members are exempt and are not coerced.
- **Delegates** are drawn by lot among volunteers, hold a mandate of one cycle, are instructed by the mandate text, and can be recalled by the assembly that sent them. A delegate cannot be drawn again during a cooldown.
- **Productive associations** hold their means of work in common use. Surplus is shared in equal parts per member, with the remainder carried over. A delegate's income is protected: the delegate returns to the prior income, indexed to prices, with no premium.
- **Justice** is settled by a panel drawn by lot, admitted only with the consent of both parties. An award requires the consent of the whole panel; otherwise the case returns to the parties.
- **Defence** is communal and made only of volunteers, with no ranks and no standing force.
- **Learning** is open to everyone. It is never a condition for taking part.
- **Technical reports** inform decisions. They are advisory and never binding.

## Quick start

```bash
uv sync --all-extras --all-groups
uv run cibersoc-sim --locale pt
```

The `--locale` option accepts `en-GB`, `pt` or `es`.

## Verification

```bash
uv run pyright src/cibersoc
uv run python -c "from pathlib import Path; from cibersoc.audit import audit_clean_code_compliance as a; print(a(Path('src/cibersoc')))"
```

The second command checks that the source has no comments and no docstrings. The full test suite runs with `QT_QPA_PLATFORM=offscreen uv run pytest`.

## Layout

```
src/cibersoc/
  application/   FederationWorkspace and the demonstration (no Qt)
  charter/       the twelve refused principles
  economy/       productive association ledger and delegate protection
  federation/    assemblies, mandates, network, agreements, arbitration, defence
  i18n/          localisation catalogues (en-GB, pt, es) and translator
  knowledge/     sparse matrices, advisory technical report, open learning
  lottery/       commit–reveal beacon, DRBG, Merkle proofs, quotas, draws, rotation
  audit.py       clean-code and project-integrity checks
  cli.py         command-line report
  ui/            desktop window, theme, icons, widgets
docs/            manuals in en-GB, pt and es
```

## Limits of this model

- The model does not compare regimes. A comparison needs measured data, and the previous comparison was circular: its targets were fixed by hand. It has been removed.
- Technical figures in the demonstration are illustrative inputs, not empirical estimates.
- Refusal messages are produced by the domain in English.

## Licence

MIT. See [LICENSE](LICENSE).
