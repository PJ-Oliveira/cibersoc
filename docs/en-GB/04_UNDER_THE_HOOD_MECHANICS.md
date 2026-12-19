# 4. Under the Hood

## 4.1 Module map

| Package | Responsibility |
| :--- | :--- |
| `application.workspace` | Builds the federation, runs the demonstration, keeps the log. No Qt. |
| `federation.assembly` | Proposals, stances, resolutions. No counting. |
| `federation.mandate` | Delegate mandates drawn from an adopted resolution; recall; completion. |
| `federation.network` | Units and federations. Adherence and withdrawal. Refuses any command. |
| `federation.agreements` | Proposes an agreement to every unit of a federation, and reads the status of each unit. |
| `federation.arbitration` | Panel drawn by lot with the consent of both parties; award only on full consent. |
| `federation.defence` | Volunteer commitments for communal defence and mutual aid. |
| `lottery` | Commit–reveal beacon, DRBG, Merkle root, Hamilton quotas, draws, rotation cooldown. |
| `economy.productive_association` | Membership, equal surplus, carry-over, usufruct check. |
| `economy.delegate_protection` | Suspension, compensation at prior income indexed to prices, reinstatement. |
| `knowledge` | Sparse matrices, advisory technical report, open learning register. |
| `charter` | The twelve refused principles. |

## 4.2 Consent

`Assembly.resolve` reads the stances of the members.

- Every member must have a stance. An incomplete round raises an error.
- Consent and reservation are binding. Stand-aside is not.
- An objection with rounds left returns the proposal as `RETURNED_FOR_AMENDMENT`. The stances are cleared and the proposal is amended.
- After the limit of rounds, the objectors are exempt. The state is `ADOPTED_WITH_EXEMPTIONS`.

A resolution carries a hash of its content, so a record can be checked later.

## 4.3 Lot

`draw_by_lot` takes the pool, the number of seats, and a beacon. The beacon is commit–reveal: every source publishes a commitment, then reveals its seed. At least three sources are required. The seed drives an HMAC counter-mode generator. A rejection-sampling step removes bias. The draw returns a proof with the Merkle root of the pool and of the result, and `verify_lottery_proof` recomputes it.

## 4.4 Delegates

A mandate can be issued only from an adopted resolution with the scope `MANDATE`. The pool is the set of volunteers who are not in cooldown. A delegate drawn in one cycle cannot be drawn again in the next. The sending assembly can recall the mandate; no other body can.

## 4.5 Surplus

`distribute_period_surplus` uses `Decimal` with rounding towards zero. The equal share per member is the net distributable profit divided by the number of eligible members, to the cent. The remainder is carried to the next period. A period with no surplus still produces a receipt. The receipt carries a hash.

## 4.6 Delegate protection

Suspension records the prior income and the price index at entry. Compensation is the prior income multiplied by the ratio of the current index to the entry index, with no premium. A removal attempt before the stability period ends raises an error unless serious misconduct is proven.

## 4.7 Refusals

`count_votes` always raises `VotingRefusedError`. `command` always raises `AuthorityRefusedError`. The refusal is recorded in the log with its kind and reason. These are the only two paths that a caller might expect to exist, and they exist in order to refuse.

## 4.8 Clean-code rules

`audit_clean_code_compliance` tokenises every Python file. It fails on any comment and on any docstring. `audit_project_integrity` checks that the required files exist.
