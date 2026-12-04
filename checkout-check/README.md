# Checkout Check

## What this is

A tool that tests Eye Gel offer pages the way a shopper would, then checks
that checkout received the right product, price, gifts and shipping. It runs
only on the staging (test) copy of the site, and only when a person starts it.

## Why it exists

An offer page can look right while the cart behind it is wrong. Page and
screenshot checks cannot see this. Checkout Check reads the real cart and
checkout, so it catches problems such as:

- the wrong pack reaching checkout;
- a promised free gift missing or charged;
- shipping charged when it should be free;
- totals that do not add up.

## What it produces

- For each test (a **case**): saved evidence, including screenshots, every cart
  read, the page script that was loaded and a safety log.
- A graded report with **PASS**, **WARN** or **FAIL** for every check, and an
  overall result per case.
- Results are read by the person who ran it. Nothing is posted to Slack and
  nothing runs on a schedule.

It is an investigation tool, not a sign-off that the live site is correct.

## How it works

1. **Optional change check.** A small probe downloads the current page script
   and the intents registry (marketing's list of intended behavior). It
   reports whether either changed since last time.
2. **Run cases.** For each case, an automated browser opens the staging offer
   page on desktop or mobile, takes the quiz if there is one, and picks the
   requested pack and purchase type.
3. **Go to checkout.** It clicks the checkout button and reads the cart twice,
   2.5 seconds apart. If asked, it fills in a test name and shipping address
   to reveal shipping and tax. It never enters email, phone or payment, and
   never places an order.
4. **Grade offline.** An analyzer compares the saved evidence with the offers
   catalog (official prices and product IDs) and the page's rules, and writes
   the report.

Special test modes reproduce known problems, such as a shopper switching packs
very quickly ("rapid switch"). See [Test modes](#test-modes).

---

## For developers

### Requirements and known gaps

- Node.js with Playwright, and Python 3. No package install is done by the
  scripts.
- `harness.mjs` imports Playwright from a hardcoded absolute path on the
  original Linux machine (first line of the file). Point it at your own
  Playwright install before running.
- The default catalog path (`catalog-snapshots/2026-09-29/qa-targets.json`)
  and the dated run folders (`staging-runs/`) were removed from this
  repository. Pass `catalogFile` in your cases JSON.
- Because of that removal, the offline tests in `fixtures/` and
  `check-safeguards-r2.py` fail as-is: they read the removed evidence.

### Files

| File | Purpose |
|---|---|
| `trigger-check.sh` | Read-only change probe for the page script and intents registry |
| `run.mjs` | Sequential runner with session and cart budgets |
| `harness.mjs` | Browser flow for one case; exports `run(caseSpec, runDir)` |
| `expectations.mjs` | Pure function: expected cart and checkout for a case |
| `engine-pages.json` / `engine-pages.mjs` | Pages on the shared buybox engine, with their numbers and bundle capture |
| `catalog-provenance.mjs` / `catalog_provenance.py` | Saves and checks the exact catalog used per case |
| `analyze.py` | Offline grader |
| `previous-state.json` | Last recorded probe state (bundle hash, registry version) |
| `fixtures/` | Offline tests (no browser, no carts) |

### Run

Use a **new run directory** and a cases JSON with `cases` and optional
`registryFile` and `catalogFile` paths. The default registry path is
`<run>/source/live-intents.json`. Run from the workspace root.

```sh
probe_status=0
bash checkout-check/trigger-check.sh checkout-check/previous-state.json runs/NEW-RUN/source || probe_status=$?
# Exit 3 = changed, 0 = unchanged, anything else = error.
[ "$probe_status" -eq 0 ] || [ "$probe_status" -eq 3 ] || exit "$probe_status"
node checkout-check/run.mjs NEW-CASES.json runs/NEW-RUN --only PILOT-ID
python3 checkout-check/analyze.py runs/NEW-RUN --stdout-only
# Inspect the pilot's cart reads and screenshots before running more.
node checkout-check/run.mjs NEW-CASES.json runs/NEW-RUN --only NEXT-ID,ANOTHER-ID
python3 checkout-check/analyze.py runs/NEW-RUN
```

To run checkout only when something changed, match exit 3 explicitly so a
network error never starts a checkout:

```sh
status=0
bash checkout-check/trigger-check.sh STATE.json runs/NEW-RUN/source || status=$?
case "$status" in
  3) node checkout-check/run.mjs NEW-CASES.json runs/NEW-RUN --only PILOT-ID ;;
  0) printf '%s\n' 'No change; no checkout run' ;;
  *) exit "$status" ;;
esac
```

### Change probe (`trigger-check.sh`)

- Makes exactly 2 read-only GETs (EG41 bundle and intents registry), follows
  no redirects, and saves the bytes without overwriting.
- Prints bundle SHA-256, registry `version`/`updatedAt` and CHANGED or
  UNCHANGED. Exits **3** for CHANGED, **0** for UNCHANGED.
- Leaves the comparison state alone unless you pass `--update-state <file>`.
  That file must live away from evidence (for example
  `checkout-check/state/`). Unsafe targets exit **2** before any fetch: evidence
  folders, folders with case evidence, symlinks, or files that are not
  trigger-state JSON.
- Never starts a browser or sends a notification.

### Runner (`run.mjs`)

```
node checkout-check/run.mjs <cases.json> <runDir> [--max-sessions N] [--only id,...]
```

- Runs cases one at a time. Cases with `"enabled": false` are skipped.
- Hard cap of **12 browser sessions** per run directory. `--max-sessions` can
  lower it, not raise it. Reservations in `sessions/session-N` persist across
  crashes.
- An existing `cases/<id>` is refused. Never delete reservations or case
  folders to retry; use a new case ID (for example `M-bof-1s-r2`).
- No automatic retries. The batch stops on a harness error.
- If the config sets `budget.maxCartCreates` (at most 24), every cart creation
  is reserved in `cart-create-operations/op-N` before it is sent. Boundary
  cases always keep a 24-cart guard.

### Case format

```json
{
  "id": "M-bof-2s-r3",
  "slug": "eg41-bof",
  "box": 1,
  "mobile": false,
  "target": "2s",
  "address": true,
  "history": "settled"
}
```

- `target`: pack and purchase type. `1s`/`2s`/`3s` = subscription;
  `1o`/`2o`/`3o` = one-time.
- `box`: buybox 1 or 2. Box 2 (`#main-offer-2`) has gifts unlocked already.
- `mobile`: desktop is 1440×1000; mobile is 390×844 with touch.
- `address`: fill the test address to reveal shipping and tax.
- Optional: `registryFile`, `catalogFile` (per case overrides top level),
  `acceptedBundleSha256` (array), `delay`, `gapMs`, `returnToCtaMs`.

Each case saves its own copy of the registry, catalog and (for engine pages)
`engine-pages.json`, with their hashes.

### Test modes

`history` selects the flow:

- **`settled`** (default): load page, let the cart settle, take the quiz,
  select the target and go to checkout.
- **`reused`**: select a decoy pack first (2s→3s, 3s→2s, 1s→2s; same mapping
  for one-time), verify it, then select the target. Either cart reuse or
  replacement is accepted and reported.
- **`rapid`**: reproduces the rapid-switch bug. Only eg41-bof or a page in
  `engine-pages.json`, with `target: "1o"`, `delay: 900`, `address: false`.
  After a verified 1-pack OTP cart, it clicks 2-pack → 900 ms → 1-pack →
  checkout, then reads the destination cart twice and stops.
- **`boundary`**: like `rapid`, but with explicit `gapMs` and `returnToCtaMs`,
  to find where the outcome changes. Engine pages only. Uses non-pausing
  debugger probes on `updateCartDebounced`, `saveCartState` and
  `getCheckoutUrl`, and never adds `debug=true` (it loads localhost assets).

### What the analyzer checks

For normal cases:

- each cart read separately: variant IDs, plans, quantities and required
  lines;
- gifts at $0, intended discount codes and whether they apply;
- checkout rows, subtotal, first-shipment shipping and tax arithmetic;
- address readback: the test address must still be in place after the waits.
  The harness repairs drift up to 3 times; unresolved drift is
  `address mismatch`.

Missing evidence is a FAIL, never silently zero. `FIRSTORDERDISCOUNT-60DAY`
not applying is recorded without failing. Merchandise gifts on
eg41-bof-otp-gifts are optional (scope undecided) but must be free if present.

For `rapid` cases:

- click gap must be 850–1100 ms and return→checkout ≤ 250 ms, with at least 1
  cart update for the original cart still in flight at the return click;
- right cart but missed timing = **INVALID-TIMING** (never counts as a pass);
- any 2-pack in either cart read = **FAIL wrong-pack** (takes precedence);
- both reads must hold exactly the 1-pack variant, quantity 1, no plan, $29.99;
- every loaded bundle hash must be in `acceptedBundleSha256` (or the fixed
  baseline `a6839205…`), else **FAIL unaccepted-bundle**.

For `boundary` cases: ±150 ms tolerance on both intervals, else
INVALID-TIMING. The analyzer also predicts wrong-pack from the probes and
reports predicted vs actual.

Warnings that keep `pass: true`:

- **`WARN [ko-1]`**: a lip gloss, guarantee or `FIRSTORDERDISCOUNT-60DAY` row
  vanished from the cart after the address step, but checkout still shows it
  FREE and the total equals subtotal plus estimated tax. Anything else
  missing or charged still fails. Rules come from `ko1Rules` in
  `expectations.mjs`.
- **`WARN [catalog-registry-drift]`** and **`WARN [catalog-unbound-deploy]`**:
  catalog provenance cannot be tied to a deploy yet, so readable catalogs
  always warn.
- **`WARN historical-no-readback`**: only for old logs with no
  `harnessFeatures` field.

`--stdout-only` prints without writing. Otherwise the report is written as
`analysis.json`, or with a content-hash suffix if one already exists.

### Engine pages

Pages on the shared buybox engine (`headless-cdn/src/js/offers/engine/`) are
listed in `engine-pages.json` with offer code, bundle URL, buyboxes and pack
numbers. Today only `eg41-3pack` (EG41V1, 1 buybox) is listed. The catalog
has no packages for it, so its numbers come from upstream
`offer-configurations.ts` and are cross-checked against catalog variant IDs.
Engine cases must list the loaded bundle hash in `acceptedBundleSha256`.

To add another EG41 page: confirm it is in the catalog, review its script and
registry exceptions, then run one pilot. Other product families need new
expectation and selector work; do not reuse EG41 rules.

### Safety

The harness blocks, before any page loads:

- live offer hosts (`deals.beautyco.example`, `amazon.beautyco.example`),
  Intelligems and named trackers;
- redirects to anywhere except staging `/offers/` and known Shopify checkout
  hosts;
- order, payment and other checkout write operations (only Proposal,
  Negotiate, ActivatedExtensionMetafields and PostPurchaseData are allowed);
- all checkout clicks, except at most 1 "order summary" disclosure click on
  mobile when the summary is collapsed;
- all typing except first/last name, address, city, ZIP, country and state.
  The only key press is Tab after ZIP.

It never enters email, phone or payment, never clicks pay/continue/submit,
never places an order, never changes store settings and never sends Slack
messages.

**Cost:** about 1 anonymous cart per case on the production-connected store,
plus updates and rate lookups. Rapid and boundary cases can create 2. Actual
cart-creation counts are recorded per case.

### Offline tests

| Command | Covers |
|---|---|
| `python3 checkout-check/fixtures/test_catalog_provenance.py` (workspace root) | Catalog capture and checks |
| `python3 fixtures/test_review.py` (this folder) | Provenance, history modes, rapid grading, ko-1, probe exit codes |
| `python3 fixtures/test_engine_rapid.py` | Engine-page rapid grading |
| `python3 fixtures/test_engine_boundary.py` | Boundary mode; probes run in local Chromium with all external requests blocked |
| `python3 check-safeguards-r2.py` | Safety blocks unchanged byte-for-byte |

None of them create carts. All of them currently need the removed evidence
folders (see [Requirements and known gaps](#requirements-and-known-gaps)).
