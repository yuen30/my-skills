Read when writing or reviewing backend, domain or Flutter code in any stack, when deciding where a helper function goes, or when setting up formatter/linter/type-check config.

# OOP and clean code (user rules)

## OOP per stack

| Stack | Shape |
|---|---|
| Laravel | Action/Service classes (`final`), DTOs as `readonly class`, PHP Enums, Repository interfaces bound in a service provider |
| Django | Service classes that take dependencies in `__init__`; models hold data and their own invariants only |
| Go | struct + `NewX(deps)` constructor + methods; interfaces declared by the consumer, kept small |
| Rust | struct + `impl`; traits as ports; constructors `new()` |
| Flutter | classes and widget classes; services injected, not created inside widgets |
| React/Next.js | function components + hooks (class components are legacy); OOP stays in domain/service code, UI uses composition |

- Inject dependencies through the constructor; never `new` a collaborator (DB, API client, clock, mailer) inside a class.
- Composition over inheritance: at most one level of your own inheritance; framework base classes don't count.
- One class, one reason to change. A class named `*Manager`, `*Helper` or `*Utils` is a sign it does too much.
- Value objects for business values (`Money`, `TaxId`, `DocumentNumber`): validated in the constructor, immutable.

## Clean code limits (review flags, not hard failures)

- Function ~30 lines, file ~300 lines, UI component ~200 lines. Over the limit: split by responsibility, not by line count.
- Max 3 parameters; more becomes a DTO/options object.
- Max 2 levels of nesting; use early return / guard clauses.
- No magic numbers or strings: enums or named constants (`DocumentStatus::Posted`, not `'POSTED'` scattered).
- Names say what, not how: `calculateVat`, not `process`, `handleData`, `doStuff`.
- No commented-out code, no dead code, no TODO without an issue link.

## Enforce with tools, not memory

Configure the limits above in the stack's linter so CI checks them. Size/complexity rules are `warn`; formatter, type errors and lint errors fail CI.

| Stack | Formatter | Linter (rules matching the limits) | Types |
|---|---|---|---|
| TypeScript | Prettier | ESLint: `max-lines` 300, `max-lines-per-function` 30, `max-params` 3, `max-depth` 2, `complexity` | `strict: true`; no `any` (use `unknown` + narrowing) |
| Go | `gofmt` | golangci-lint: `funlen`, `nestif`, `gocyclo`, `revive` | no `any`/`interface{}` in domain |
| Rust | `rustfmt` | `clippy` with `too_many_arguments`, `too_many_lines`, `cognitive_complexity` (thresholds in `clippy.toml`) | compiler |
| Laravel | Pint | Larastan (PHPStan) level 6+ | `declare(strict_types=1);` every file, typed params and returns |
| Django | `ruff format` | ruff incl. `PLR0913` (args), `C901` (complexity) | type hints on every function, mypy |
| Flutter | `dart format` | `dart analyze` + `very_good_analysis` | sound null safety |

- New project: full config from the first commit.
- Existing project: never mass-fix. Use a baseline so only new code is checked: `phpstan analyse --generate-baseline`, golangci-lint `--new-from-rev`, ESLint bulk suppressions (`--suppress-all`, ESLint 9.24+), mypy per-module overrides; otherwise lint only changed files in CI.
- Use the project's existing config if one exists; tighten it only when the user agrees.

## No dumping-ground utils

A file or class named `utils`, `helpers` or `common` that mixes concerns grows forever. Name files by topic and place them by owner.

Bad:

```ts
// lib/utils.ts: 800 lines, imported by every feature
export function formatMoney(v: string) {}
export function validateTaxId(id: string) {}
export function calcVat(amount: string, rate: string) {}
export function fetchCustomer(id: string) {}        // API call mixed with formatting
export function canApproveReceipt(user: User) {}    // one feature's permission rule
```

Good:

```
lib/format/money.ts              formatMoney, bahtText      (shared, no business rules)
lib/format/date.ts               toThaiDate
domain/tax/tax-id.ts             validateTaxId              (business rule, tested)
domain/tax/vat.ts                calcVat
infrastructure/api/customer.ts   fetchCustomer              (I/O)
features/receipt/permissions.ts  canApproveReceipt          (single owner stays in its feature)
```

Backend, same rule:

```php
// Bad: app/Helpers/Helper.php, static grab bag
Helper::calcVat(...); Helper::bahtText(...); Helper::sendLine(...);

// Good: one class per responsibility, injected
final class VatCalculator { public function calculate(Money $amount, VatRate $rate): Money {} }
final class BahtTextFormatter { public function format(Money $amount): string {} }
interface Notifier { public function send(Message $m): void; } // LineNotifier implements it
```

Test: if the only name you can give a file is `utils` or `helper`, it is not split correctly yet. Single-owner code stays in its feature; move it to shared on the second real user.
