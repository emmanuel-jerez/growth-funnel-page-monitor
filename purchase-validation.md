# Shopify purchase-path validation

> **September 29, 2026 note:** [Registry v2026-09-29.4 and catalog comparison](catalog-snapshots/2026-09-29/comparison.md) supersede the September 24 current-intent statements below: historical prices/IDs match the catalog; the S&S line is now 67/64/20 (3/2/1), lip gloss replaces towels, bof has no Value pill and redesign has $84 Value. Catalog access is resolved. Checkout/preloader logic is unchanged through origin/main; rapid-switch and actual $0 staging shipping remain open. No new cart or checkout test; all measurements below remain historical.

> **Status update (2026-09-24):** Reconciled against registry **v2026-09-22.1**. Rapid-switch wrong-pack checkout remains a bug; 1-pack one-time free shipping, the 66% CTA, marketing gift values, and the $0 recurring guarantee are intended. The September 18 missing-code finding is likely fixed by `de6533e` (redesign extension `1b3cedc`), based on source at `c875753` and the saved live bundle; actual $0 shipping still needs a staging address check. These historical runs created real production carts; future interaction must use staging. See [README](README.md) for the protocol and full reconciliation.

Tested September 18, 2026 on https://deals.beautyco.example/eg41-bof. Scope: all six pack/mode combinations from each of the two buyboxes, through real Shopify cart creation and checkout rendering. No order was submitted.

## Result

12 of 12 cases have detailed cart evidence and correct selected merchandise, plans, free items, and product subtotals; 6 also have a rendered checkout with the expected subtotal. The historical checker marked 11/12 as passing because it expected no discount codes on 1-pack one-time. That expectation is superseded by `eg41-3`; the measured code difference remains in the evidence, but retained free shipping is intended. Prices and plans match `eg41-1`; independent offers-catalog comparison remains pending.

**Expanded follow-up:** the [80-case shipping-pattern study](#expanded-shipping-pattern-study) below confirmed that cart history and checkout timing determined whether a shipping code was present in the September 18 bundles. It also reproduces a separate rapid-switch bug that sends a 2-pack/$59.98 cart from a displayed 1-pack/$29.99 selection. The original matrix is historical evidence, not a purchase-correctness sign-off.

Each case used a new anonymous desktop browser context (1440 × 1000, Chromium 134). The quiz was completed with one concern, then the requested pack and purchase mode were selected in the tested buybox and its actual CTA clicked. Cart preloading and the site's own cart mutations were allowed. Non-commerce third-party writes were blocked; service workers were disabled. No customer details, address, or payment information were entered. Results apply to the default US checkout and clean sessions without an additional discount URL parameter.

All six upper-buybox cases rendered checkout. All six lower-buybox cases reached the matching Shopify checkout URL but displayed “Your connection needs to be verified before you can proceed.” Their cart contents were independently read from Shopify; their rendered checkout summaries remain unverified.

## Prices and contents

Amounts are USD. “Product subtotal” includes applied product discounts and free items, before tax and any shipping. The estimated checkout totals below are from the upper-buybox runs and are observations, not guaranteed final charges: checkout defaulted to California, showed estimated taxes, and still requested an address for shipping.

| Pack | Mode | Upper buybox | Lower buybox | Product subtotal | Observed checkout total | Cart extras |
|---|---|---|---|---:|---:|---|
| 1 | subscription | Pass | Cart pass; checkout unverified | $23.99 | $25.73 | Free guarantee |
| 1 | one-time | Pass | Retained shipping code; checkout unverified | $29.99 | $32.16 | None |
| 2 | subscription | Pass | Cart pass; checkout unverified | $39.98 | $42.88 | Free guarantee + 3 free gifts |
| 2 | one-time | Pass | Cart pass; checkout unverified | $55.98 | $60.04 | None |
| 3 | subscription | Pass | Cart pass; checkout unverified | $50.97 | $54.67 | Free guarantee + 3 free gifts |
| 3 | one-time | Pass | Cart pass; checkout unverified | $77.97 | $83.62 | None |

- Every pack uses its own bundle variant at quantity **1**, including the 2- and 3-packs. The product variants were 47890348998708 (Targeted Fix), 47890355650612 (Double Coverage), and 47890355814452 (Full Face Coverage).
- Subscriptions attach plans 3790078004, 3790110772, and 3790143540 respectively. Shopify returns “Deliver every 30 days,” with per-delivery product prices of **$29.99 / $59.98 / $89.97** before the first-order discount. These are returned plan prices; an actual renewal charge was not executed.
- All subscription carts include guarantee variant 48079663792180 on selling plan 3667198004. Its returned line total and plan price are **$0.00**. Checkout describes it as “Deliver every 30 days” and says the order has recurring charges for multiple items.
- The 2- and 3-pack subscriptions also contain exactly one each of towels (47907688415284), neck cream (48037798346804), and mystery gift (48292386373684), all **$0.00 net** and with **no selling plan**. The free-shipping benefit is not an additional merchandise line.
- One-time carts contain only the selected bundle, with **no selling plan**, gifts, or guarantee insert. The rendered upper-buybox checkouts do not show the subscription membership disclosure; lower-buybox checkout content was blocked.
- No upsell step appeared between the tested CTA and Shopify checkout. No unexpected merchandise appeared in these carts.

## Discounts

Subscription FIRSTORDERDISCOUNT-FP-1PACK/2PACK/3PACK discounts were applicable, reducing product prices by $6.00 / $20.00 / $39.00. One-time OTPDISCOUNT-2PACK and OTPDISCOUNT-3PACK were applicable, reducing prices by $4.00 / $12.00. In the September 18 tests, the upper-buybox 1-pack one-time cart had no discount code. The lower-buybox case retained codes as described below: free shipping matches `eg41-3`; the other retained codes were inapplicable and changed no price.

FREE-SHIPPING-FIRST-TIME was applicable for all subscriptions and 2-/3-pack one-time carts. Shipping itself remained “Enter shipping address,” so this confirms coupon applicability, not an address-specific delivered total.

**September 24 source note:** both current builders add FREE-SHIPPING-FIRST-TIME to 1-pack one-time on the three named pages; this likely fixes the historical missing-code result, but no new cart or shipping-rate test was run. See the [source review](README.md#september-24-source-review).

FIRSTORDERDISCOUNT-60DAY was sent for subscriptions but initially returned inapplicable and was absent from the rendered upper-buybox checkout carts' active codes. This did not add a charge: the guarantee was already free under its selling plan.

## Findings

Classifications below were updated September 24 against [registry v2026-09-22.1](intents/funnel-intents-2026-09-22.1.json); measurements remain from September 18.

1. **Open bug: rapid pack reversal sends the wrong merchandise to checkout.** A 1-pack one-time → 2-pack → ~900 ms → 1-pack → checkout sequence produced a 2-pack/$59.98 cart while the page showed 1-pack/$29.99 in **8/8** tests. This violates `g1` and is not covered by an intent. Reproduce on staging before reporting to #cro-prod-health with user confirmation. See the [expanded study](#expanded-shipping-pattern-study).
2. **Confirm fresh 1-pack one-time carts actually ship free as promised.** Free shipping is intended on `eg41-bof`, `eg41-bof-gifts`, and `eg41-redesign` (`eg41-3`). Reused carts retained applicable FREE-SHIPPING-FIRST-TIME, which matches that outcome. Retained FIRSTORDERDISCOUNT-FP-*, FIRSTORDERDISCOUNT-60DAY, and OTPDISCOUNT codes were inapplicable and changed no price. September 18 fresh carts had no shipping code, including after that day's callout rollout; no address was entered. **September 24 source finding:** likely fixed by `de6533e`, extended to redesign by `1b3cedc`. The mechanism is FREE-SHIPPING-FIRST-TIME, now added by both builders and present in the saved live bundle; this is not a tested shipping result. Compare fresh/reused staging checkouts with the test address in [README](README.md#read-first).
3. **Prices and plans pass against `eg41-1`.** The original matrix's first-order prices, renewal plan prices/IDs, and one-time prices match the registry. This is not independent catalog validation (`g1`) or an executed renewal.
4. **“66% Off First Order” is intended (`eg41-7`).** The 2-/3-pack CTA uses the eg41-bof 66/66/20 clamp. Measured Shopify product prices remain $39.98 against $59.98 (about 33% off) and $50.97 against $89.97 (about 43% off), as on the pack cards. The 67% banner is marketing-owned (`g7`). The previous discrepancy classification is superseded; no independent catalog check or gift-inclusive calculation was completed.
5. **Gift reference values are intended marketing values (`eg41-6`), not cart prices.** The inspection recorded $10.00 mystery-gift and $10.00 towels tiles; Shopify returned $5.00 and $0.00 base prices respectively, with both free to the buyer. The registry says eg41-bof keeps its own tile values and “$69 Value”; it does not establish that these historical $10 tiles are current. The previous discrepancy classification is superseded.
6. **The recurring $0 guarantee is intended (`g3`).** Its selling plan causes checkout to describe multiple recurring items, but no paid guarantee charge was found. Customer-clarity wording is at most a suggestion for the team, not a bug; do not remove or price the line.

The original 12-case matrix found no mismatch in selected bundle, purchase mode, first-order product subtotal, or free merchandise (`g3`, `g4`, `eg41-2`). The later rapid-switch result is the only open purchase bug. Final shipping and the other [limitations](#evidence-and-limitations) remain unverified.

## Discount-state follow-up

Investigated September 18, 2026; interpretation updated September 24. Both buyboxes showed the same history-dependent code retention in those historical runs. Retained free shipping is intended (`eg41-3`); the fresh-cart path must be checked for actual shipping charges. The traces below explain the code-list difference, not a confirmed shipping overcharge.

### Confirmed cause

Both buyboxes bound to the same checkout handler, selection state, and preloader in the September 18 capture of the [offer bundle URL](https://cdn-wf.beautyco.example/js/offers/eg41-quiz-gift-pack.js). The URL can change; the captured source is the evidence for the analysis below. A [captured, formatted copy](discount-investigation/offer.pretty.js) preserves the original identifiers; [source hashes](discount-investigation/source-manifest.json) identify the inspected snapshot.

The following numbered trace describes the September 18 bundle, before the September 21 code fix.

1. `buildDiscountCodes` returns `[]` for 1-pack `buy-once`, provided the page URL has no extra `discount` parameter.
2. `updateExistingCart` converts that empty array to `undefined` at line 4621: `await b.updateCart(r, s, 1, a, i.length > 0 ? i : void 0)`.
3. `updateCart` updates merchandise and attributes, but calls `applyDiscountCodes` only if its discount argument is truthy (lines 1213–1220). Consequently, no `cartDiscountCodesUpdate` is sent for this transition.
4. The preloader saves the cart as synchronized. Its readiness check compares only package and purchase mode (lines 4522–4530), so it offers the checkout URL despite the stale discount state.

This was a deterministic omission on the September 18 reused-cart path. Timing determines whether checkout uses that path: if the preloader is not synchronized, the checkout handler creates a fresh cart whose discount list defaults to `[]`. That explains the original upper/lower difference without requiring different CTA logic.

**September 24 source note:** at `c875753`, `updateExistingCart` still passes `discountCodes.length > 0 ? discountCodes : undefined` ([offer source](headless-funnel/headless-cdn/src/js/offers/eg41-quiz-gift-pack.ts), line 675). The [shared `updateCart`](headless-funnel/headless-cdn/src/utils/shopifyCheckout.ts), line 929, still gates `applyDiscountCodes` with `if (discountCodes)`: `undefined` skips reconciliation, while `[]` would clear codes. The saved live bundle retains the equivalent `i.length>0?i:void 0`. The current builder now returns `[FREE-SHIPPING-FIRST-TIME]` for 1-pack one-time on bof/bof-gifts/redesign, plus any URL code, so this empty-list omission no longer applies there. It remains relevant for selections whose intended list is empty, such as 1-pack one-time on other EG41QGP pages with the $4.99 profile rate (`eg41-3`). The historically retained inapplicable codes were harmless but untidy.

### Controlled reproduction

Each follow-up case used a new anonymous desktop context, waited for the starting cart to finish preloading, selected the 1-pack one-time option through the requested buybox, and waited for the page to mark that cart synchronized. The cart was read before and after clicking the actual CTA. The harness intercepted the checkout navigation at `/cart/c/` and verified that its URL matched the saved preloaded cart; checkout rendering and shipping quotes were not attempted in these final runs.

The site's experiment script sometimes redirected initial attempts to `/eg41-flip-game`, which is outside this investigation. Registry `g11` now confirms that these Intelligems split-test redirects are intended. The final controlled matrix blocks `cdn.intelligems.io` to keep `/eg41-bof` loaded. Other restrictions match the original anonymous-cart testing: service workers disabled and non-commerce third-party writes blocked. Initial harness attempts were superseded after correcting the commerce-host allowlist and intercepting Shopify's initial `/cart/c/` navigation rather than its later checkout redirect.

| Starting cart → 1-pack one-time | Upper buybox | Lower buybox |
|---|---|---|
| 3-pack subscription, original bundle | Stale subscription codes + applicable free-shipping code | Same |
| 2-pack one-time, original bundle | Stale OTPDISCOUNT-2PACK + applicable free-shipping code | Same |
| 3-pack subscription, browser-local override (superseded) | Empty discount list; correct $29.99 subtotal | Same |

All four original-bundle cases reproduced the code retention. Each reused the same cart ID and retained exactly one 1-pack variant at quantity 1, with no selling plan or extras and a $29.99 subtotal. This retention also occurs when switching from another discounted one-time pack. The applicable free-shipping benefit is intended; retained product/guarantee codes were inapplicable. These are controlled reproduction counts, not an estimate of real-customer frequency.

Evidence: [case summary](discount-investigation/summary.json), individual `discount-investigation/box-*.json` files with request/response timelines and before/after cart queries, and the [reproduction harness](discount-investigation/reproduce.mjs). **Production warning:** do not run this preserved harness as written. Its historical invocation was `node /home/emi/webpage-monitor/discount-investigation/reproduce.mjs`; it hardcodes production and creates real anonymous carts. Future reruns must use a separately retargeted staging copy under the [README protocol](README.md#read-first). The file records local Playwright/Chromium paths; its `ONLY` filter limits a run and its written summary to the selected case. Preserve original outputs.

### Proposed correction

**Superseded proposal — do not apply unmodified.** The September 18 experiment passed the complete list to the updater, but the then-current builder returned `[]` for 1-pack one-time. That would strip its intended free-shipping code on eg41-bof. `eg41-3` now settles the policy: 1-pack one-time ships free on eg41-bof, eg41-bof-gifts, and eg41-redesign.

**September 24 source update:** `de6533e` already added FREE-SHIPPING-FIRST-TIME to both builders on bof/bof-gifts; `1b3cedc` extended the rule to redesign. Passing the current complete list would preserve that benefit; the historical override against the old builder would not. The reused-cart `[]` → `undefined` omission still exists for other selections with an empty intended list. Reconcile the complete list for the latest selection, including intentional URL-provided codes, instead of retaining unrelated prior codes. Reserve `undefined` for intentionally leaving discounts unchanged. An empty list is appropriate only when the complete intended list really is empty; it is not the standalone correction for these pages.

**Historical override result, not a validated policy fix:** passing `i` directly in `await b.updateCart(r, s, 1, a, i)` caused `cartDiscountCodesUpdate` with `discountCodes: []`. Both browser-local cases returned no user errors, an empty discount list, the original cart's checkout URL, the correct 1-pack one-time variant, and a $29.99 subtotal. This confirms code clearing, not correct free shipping. The two cases covered the 3-pack subscription transition; the full 12-path matrix, other starting packs, explicit URL discounts, mobile, and failure scenarios were not rerun with the override. No address-specific shipping quote was obtained.

Also harden error handling before release: the captured `applyDiscountCodes` function (lines 1497–1542) silently catches request failures and evaluates `userErrors.length > 0` without acting on it. A failed discount update could therefore still be marked synchronized. Propagate these failures and only save a ready cart after discount reconciliation succeeds. Failure handling and rapid selection changes need separate regression coverage.

No production source or store configuration was changed. Any correction tested here is a browser-local response override of the downloaded bundle.

## Expanded shipping-pattern study

Follow-up on September 18, 2026. “Free shipping” in the results below means Shopify returned `FREE-SHIPPING-FIRST-TIME` with `applicable: true`. It does **not** mean an address-specific $0 shipping quote was obtained. Absence of that code also does not establish a particular shipping charge.

**80 completed destination-cart tests:** 54 main cases, 14 additional history/URL/rapid-switch cases, and 12 cases pinned to the newer bundle. This includes both buyboxes, 10 mobile-emulation cases, checkout-delay repetitions, clean and previously discounted carts, reloads, cross-buybox selections, explicit URL discounts, and subscription controls. All 80 have a successful destination-cart query. **72 matched the intended merchandise and subtotal; 8 rapid-switch cases did not.** These are deliberate test scenarios, not estimates of customer failure frequency.

### Patterns confirmed

In the September 18 bundles, the 1-pack **subscription** intentionally receives the shipping code; all four subscription control cases had applicable shipping and the correct $23.99 subtotal. The presence of a shipping code on 1-pack **one-time** depends on the cart's history and whether checkout reuses that cart or creates a new one. Both buyboxes share this behavior; the settled desktop/mobile matrix found no device-specific exception.

| Sequence ending at 1-pack one-time | Applicable free-shipping code | Evidence |
|---|---|---|
| Let any 1-/2-/3-pack subscription cart settle, then switch and let the update finish | Yes | All subscription starting states in the 20-case desktop/mobile matrix |
| Let a 2-/3-pack one-time cart settle, then switch and let the update finish | Yes | All one-time starting states in the same matrix; **20/20 total** retained the code |
| Switch from prepared 3-pack subscription and click checkout after 0, 300, or 1,000 ms | No | **12/12** created fresh destination carts with no codes |
| Same switch, but wait 2,500 ms before checkout | Yes | **4/4** reused the updated cart and retained shipping |
| Delay an in-flight cart update, then click checkout | No | Both buyboxes fell back to a fresh cart |
| Select 1-pack one-time before the first cart is created, then wait | No | Both buyboxes created and reused clean carts |
| Start with that clean cart, visit 2-pack one-time or 1-pack subscription, let it settle, then return | Yes | **4/4** clean-start round trips acquired and retained shipping |
| Reload a clean 1-pack one-time session and promptly reselect it | No | Both tested sessions retained the clean cart |
| Reload a cart already carrying shipping, then reselect 1-pack one-time | Yes | The saved cart can preserve the applicable shipping code across reloads |
| Use `?discount=FREE-SHIPPING-FIRST-TIME`, even on the fresh-cart path | Yes | Both buyboxes explicitly included the URL-provided code |

The 0–1 second versus 2.5 second result is an observed timing boundary in this environment, not a fixed site rule. The handler waits about one second for analytics before checking preloader readiness; background mutation completion depends on latency. A “quick click” can therefore produce a different cart from a slower click on the same visible selection.

Even someone who never deliberately chose another pack can inherit shipping: the page initially prepares a **3-pack subscription cart** in the background. Conversely, a cart originally created without discounts retains an empty list until a discounted option adds codes. “Clean” in the historical case names means no codes, not verified shipping correctness. Switching between the upper and lower controls does not provide an independent cart.

### The live shipping label changed during testing

On September 18, the CDN bundle downloaded at **11:22 PDT** matched the earlier investigation. A second download at **11:28 PDT** had changed. In the newer bundle, `updateGiftUI` adds a pathname exception for `/eg41-bof` and `/eg41-bof-gifts`, forcing the selected-offer “Free Shipping” label to show even on 1-pack one-time. The relevant cart discount builders and empty-list omission were unchanged between those two September 18 downloads.

Wren's follow-up confirms the September 18 free-shipping callout was intended (`eg41-3`). The 11:28 PDT bundle change matches that rollout based on timing and the `/eg41-bof` + `/eg41-bof-gifts` pathname exception; linking this particular bundle to that deployment is an inference. See the [thread and reconciliation](README.md#status-as-of-2026-09-24). In that September 18 bundle, the page promised free shipping while its fresh one-time cart had **no shipping discount code**. No address was entered, so those tests did not establish a shipping charge. The early live cases span this rollout, so badge differences in those cases must not be attributed solely to purchase sequence. [Both source snapshots and hashes](shipping-patterns/source-manifest.json) are preserved. Explicit versioned cases use an unmodified local copy of the newer CDN bundle to make the comparison stable; they do not apply the earlier proposed fix.

The pinned newer-bundle checks reproduced this in both buyboxes: **2/2 fresh 1-pack one-time carts had no code**, while **2/2 settled reused carts retained it**, with the shipping label visible in all four. The final September 18 CDN download still matched that newer snapshot.

**September 24 source update:** `0073dff` added the September 18 display exception; `de6533e` (September 21, 20:06 +0300) subsequently added FREE-SHIPPING-FIRST-TIME to both one-time builders on bof/bof-gifts, and `1b3cedc` (September 22) extended it to redesign. The [September 24 live-bundle snapshot](source-snapshots/2026-09-24/eg41-quiz-gift-pack.js) matches that current rule; see [hash and source details](README.md#september-24-source-review). Thus the historical missing-code finding is **likely fixed by `de6533e`; verify on staging before closing**. Fresh carts on those pages should now receive the code, based on source/bundle reading only. Confirm an actual $0 shipping rate with 100 Example Ave, Gray ME 04039; no new cart test was performed.

### A second bug: rapid pack reversal can use the wrong merchandise

**September 24 classification:** this is the only open purchase bug (`g1`); “second bug” is retained in this historical heading for anchor compatibility. The former inherited-shipping bug classification is superseded. Reproduction on staging is required before reporting.

Both buyboxes produced a destination cart containing the **2-pack at $59.98**, while the page showed **1-pack one-time at $29.99**, for this sequence:

1. Prepare a 1-pack one-time cart.
2. Select 2-pack one-time.
3. Wait about 900 ms, allowing its background update to begin.
4. Return to 1-pack and click the actual checkout button immediately.

**September 24 source comparison:** no change found in `6336da1..c875753` to `CartPreloader.getCheckoutUrl`, `isSynced`, `preloadCart` (including in-flight serialization/retry), `updateCartDebounced`, or `EyeGelSelector.checkout` in `headless-cdn/src/js/offers/eg41-quiz-gift-pack.ts`. The shared `headless-cdn/src/utils/shopifyCheckout.ts` is unchanged throughout that range. The shipping builders changed, but these race-related checks did not. The bug remains open pending staging reproduction; the historical $59.98 outcome is not a new test result.

The trace shows the 2-pack update still running while the cached cart metadata says 1-pack. `getCheckoutUrl` checks that metadata without rejecting an in-progress update. In addition, `updateCartDebounced` can regard the returning selection as already synchronized and skip recording it as the latest requested selection. Checkout then reuses the cart while the prior update changes its merchandise. The stale subscription discount is inapplicable to the 2-pack, explaining the observed undiscounted **$59.98**, rather than the expected 2-pack one-time $55.98.

The immediate 1→2→1 reversals with no intentional pause retained the correct 1-pack in both initial tests; the debounce canceled the intermediate update before it started. This makes the in-flight update window material. See the per-case traces for `61-rapid-return-box1-from1o` and `68-rapid-return-box2-from1o`. These are destination-cart observations; no order or payment was submitted.

A representative newer-bundle repeat preserves the [1-pack/$29.99 screen immediately before clicking](shipping-patterns/75-rapid-repeat-box1-from1o-r1-before-click.png) and the [destination-cart evidence](shipping-patterns/75-rapid-repeat-box1-from1o-r1.json), including a second read 2.5 seconds later that still contains the 2-pack at $59.98.

**Repeatability:** all **8/8** tested reversals with the approximately 900 ms pause produced that mismatch: two initial cases plus three newer-bundle repetitions per buybox. All six repeated cases still had the wrong 2-pack/$59.98 cart on the delayed second read. Both no-pause controls remained correct. No GraphQL or mutation user errors were returned in the final 80-case evidence; the mismatches occurred despite successful cart mutations.

### Evidence, method, and implications

- [Machine-readable analysis](shipping-patterns/analysis.json), [case spreadsheet](shipping-patterns/results.csv), and [case definitions](shipping-patterns/cases.json). `s` means subscription, `o` means one-time. Shopify bundle quantity is 1 even for a 2-/3-pack; the analysis verifies the variant rather than treating line quantity as pack size.
- [Harness](shipping-patterns/test.mjs) and [analysis script](shipping-patterns/analyze.py). **Do not run the harness as written:** it hardcodes production and creates real carts; future reruns require a separately retargeted staging copy under the [README protocol](README.md#read-first). Each historical case uses an anonymous browser context and records selection steps, GraphQL requests/responses, displayed offer text, and the cart identified by the **actual CTA destination URL**, rather than assuming the most recently created cart is the checkout cart.
- Desktop viewport 1440×1000; mobile emulation 390×844 with touch. Default US context, no customer details or address. The experiment redirect script is blocked to keep `/eg41-bof` in scope, service workers are disabled, and non-commerce third-party writes are blocked. Final checkout navigation is intercepted before rendering. Up to three browser contexts ran concurrently.
- Timing cases use actual button clicks. Clean-start cases dispatch the normal click handlers before the scheduled initial preload; a timer observer records that window without changing the timer. Cold-start tests delay the default cart creation by seven seconds; slow-update tests delay line removal by four seconds. These controlled delays establish which execution path is taken; they are not claims about production latency.
- Initial setup attempts hit a related selection-reversal race during quiz recommendation changes. Those traces are retained under `shipping-patterns/attempts`; the settled matrix was resumed with its starting selection explicitly allowed to finish. Infrastructure-interrupted attempts are not successful cart tests.

**Remediation must preserve the decided free-shipping policy (`eg41-3`).** The code mechanism is answered by the September 24 source reading; verify actual $0 shipping for fresh and reused 1-pack one-time carts on all three pages in staging. Do not apply the empty-list proposal unmodified. Prevent checkout from reusing a cart with an in-progress or superseded update, reconcile the complete latest selection including its intended discounts, and propagate mutation failures. Discount reconciliation alone will not fix the rapid-switch merchandise race.

## Evidence and limitations

The first lower-buybox checkout attempt displayed a connection-verification page ([screenshot](purchase-evidence/connection-verification.png)). The inspection harness then stalled while reading an unfinished response. The lower-buybox matrix was rerun with bounded response collection; final case files and results supersede that incomplete attempt. No connection-verification challenge was bypassed.

- [Machine-readable checks](purchase-evidence/summary.json): expected-versus-returned checks for each case.
- `purchase-evidence/box-{1,2}-pack-{1,2,3}-{subscription,one-time}.json`: captured offer text, actual cart operations/responses, checkout text, and detailed read-only cart query. Box 1 is #main-offer; box 2 is #main-offer-2.
- Matching `-offer.png` and `-checkout.png` files show each CTA state and rendered checkout.
- [Example 2-pack subscription offer](purchase-evidence/box-1-pack-2-subscription-offer.png) and [checkout](purchase-evidence/box-1-pack-2-subscription-checkout.png).
- The detailed cart query was validated against Shopify's schema during the September 18 investigation. Its totalTaxAmount field was available in the site's 2025-07 API; the investigation recorded deprecation in newer schemas. This is historical API context, not a current compatibility check. Subscription price interpretation follows [Shopify's subscription documentation](https://shopify.dev/docs/storefronts/headless/building-with-the-storefront-api/products-collections/subscriptions).
- One initial enrichment attempt targeted checkout's internal GraphQL endpoint and returned “Parameter Missing or Invalid.” A follow-up queried the correct Storefront endpoint; the corrected cartDetail evidence supersedes that inspection error.
- Tracking/frame/service-worker errors occurred under the inspection restrictions. These were not treated as cart failures. The offer's background cart-endpoint 404s were already recorded in step 1.
- Final shipping with an address, final tax, actual payment, fulfillment, subscription creation/renewal, and customer-specific discount eligibility remain unverified. Lower-buybox rendered checkout, the new eg41-redesign, and independent offers-catalog comparison also remain unverified. No monitoring setup was performed.
