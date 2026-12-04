# Idea 3: Checkout Check

> **September 30, 2026 update:** Upstream `c6861aa` fixes the rapid-switch race; the next check is a staging rapid-switch confirmation against bundle `a6839205…`, as described in [Next steps](../README.md#next-steps).

> **September 29, 2026 evening update:** Layers 1–2 now have a limited prototype in [checkout-check/](../checkout-check/README.md): the browser flow creates/selects the real offer cart, then API reads and checkout assertions check pricing, gifts and shipping. This is the browser-backed subset of those layers, **not an API-only pricing layer**; there is no scheduler, Slack posting or order/test-payment layer. The requested EG41 matrix is complete, including passing address/mobile r2 cases; [current analyzer totals](../staging-runs/2026-09-29-matrix/README-analyzer-note.md) distinguish WARN ko-1 and historical-no-readback from failures. Ownership versus upstream Offer QA is pending with Victor. Emmanuel has deferred the rapid-switch Slack report and the Victor follow-up. The earlier notes and original design below remain history, not a description of current implementation.

> **September 29, 2026 update:** The checkout monitor remains an idea. Upstream [Offer QA](../catalog-snapshots/2026-09-29/comparison.md#upstream-offer-qa-and-remaining-gap) now covers page text and screenshots against catalog/intents, but does not validate destination carts or address-specific shipping. Catalog access is resolved via the supplied [qa-targets.json](../catalog-snapshots/2026-09-29/qa-targets.json); historical EG41 prices/IDs match it. The snapshot omits script-level gift/code lists and is not a live Shopify check. Current registry is v2026-09-29.4: EG41 3/2/1 S&S copy is 67/64/20, lip gloss replaces towels; NC’s current gift list is eye patches and Anti Wrinkle Moisturizer, so the old Eye Gel gift example below is historical (nc41-3 still names it). Read current nc41-6 for the later NC shipping/renewal rules. Tension 5’s catalog-auth blocker is resolved; refresh expected facts per authorized run. Tension 9’s checkout gap is confirmed by source reading: Offer QA checks pages only. Its actual Slack delivery and how this workspace should integrate remain open; the workflow gate appears to force posting off. The September 24 idea below remains historical, including its unresolved cadence and prohibited daily test-order layer. Nothing authorizes orders or external posting.

Captured 2026-09-24. This records what the idea is meant to do and why. It is not a spec or a decision to build. Nothing described here exists yet. The workspace still has no monitor ([README](../README.md#status-as-of-2026-09-24)).

## The idea as stated

> **What it watches:** whether the offer is actually landing correctly at checkout.
> **How often:** pricing every 15 minutes, full checkout hourly, test order daily.
> **How it works:**
> *Every Hours* — checks pricing directly through Shopify rather than a browser: builds a cart, applies the discount, and confirms the discount amount, free shipping, and total are all correct. Also confirms the discount codes are still active and haven't hit their usage cap. Does this with OTP and SUB for each product variant.
> *Hourly* — walks checkout in a browser: discount line showing, shipping reads free, no error banners, continue button works. Stops before payment.
> **What the Slack message says:** which check failed, expected vs. actual (e.g. "expected $0 shipping, got $6.95"), and the cart it was testing.

## Intention

Watch the point where money changes hands. Page checks can confirm that the funnel *says* the right thing. This check confirms that the cart and checkout Shopify builds match that promise, and that the buyer can move forward. The question it answers is: "If a buyer clicked this offer right now, would checkout show the price, discount, and shipping the page promised, and let them proceed?" Checks that stop before payment can't prove the final charge. Tax, payment, and order creation stay unverified ([limitations](../purchase-validation.md#evidence-and-limitations)).

The design has three layers, ordered from cheap and frequent to expensive and rare:

1. **Pricing truth (API, frequent).** Ask Shopify directly, with no browser, pixels, or rendering. Build a cart and apply the codes, then read back the discount, shipping, and total. Also check discount health: active, not expired, and under the usage cap. This covers every pack in both OTP and SUB.
2. **Buyer's view (browser, hourly).** Confirm that what the API says is also what a person sees: the discount line, "Free" shipping, no error banners, and a working continue button. It stops before payment.
3. **End-to-end proof (test order, daily).** Confirm that an order can actually complete. This layer is named in the cadence line but not described.

The alert must be actionable on its own: which check failed, the expected value next to the actual one, and the cart it was testing, so the reader can act without digging.

## Motivations

- **The investigation already found checkout-level failures that pages don't show.** On September 18, fresh 1-pack OTP carts had no free-shipping code even though the page promised free shipping ([shipping rollout](../purchase-validation.md#the-live-shipping-label-changed-during-testing)). That bug is likely fixed by `de6533e`, but no one has confirmed actual $0 shipping yet. A fast 1 → 2 → 1 pack switch sent a 2-pack at $59.98 to checkout while the page showed a 1-pack at $29.99, in 8 of 8 runs ([rapid-switch bug](../purchase-validation.md#a-second-bug-rapid-pack-reversal-can-use-the-wrong-merchandise)). The example alert, "expected $0 shipping, got $6.95", describes this class of failure. The $6.95 is illustrative. No shipping charge was ever measured, because no address was entered.
- **The offer depends on things that change with no deploy.** Discount codes (FP-1PACK/2PACK/3PACK, FREE-SHIPPING-FIRST-TIME, FIRSTORDERDISCOUNT-*), usage caps, end dates, shipping profiles, selling plans, and checkout functions (NC gift mapping, `nc41-3`) are configured on the Shopify side, not in the funnel code. Someone can edit them, or a code can expire or hit its cap, while every funnel page still returns 200 and looks perfect.
- **Checkout is a separate system.** It runs on `shop.beautyco.example` (`g9`), not on Webflow, and a page monitor never reaches it.
- **Manual validation doesn't scale or repeat.** The September 18 matrix (12 combinations) was a one-time, hand-run effort. The idea turns that matrix into something that runs on its own schedule.
- **Price correctness is the registry's first rule.** `g1` makes any cart total, pack price, or plan mismatch a bug. This check enforces `g1` at the only point where the number is real.

## Fears

- **Silent revenue leak.** A discount expires or hits its cap overnight, or on a heavy ad-spend day. Buyers see full price or paid shipping and abandon, or pay more than promised. Nobody notices until ROAS or conversion dashboards dip hours or days later. The 15-minute pricing cadence shows how small a window the user can tolerate.
- **Broken promise to the buyer.** The page says "free shipping" or "X% off" and checkout disagrees. That costs trust, brings complaints and chargebacks, and creates exposure for advertised claims that aren't honored.
- **Over-discounting.** Codes stack or apply where they shouldn't, which silently erodes margin. The "discount amount is correct" check implies the fear runs both ways, not only "discount missing".
- **A buyer who can't get through.** Prices can be correct while checkout is still blocked: an error banner, a dead continue button, or a verification wall. The browser layer exists for this fear.
- **Hearing it from customers first.** The monitor should find problems before support, marketing, or the ad platforms do.
- **A monitor nobody trusts.** If it alerts on intended behavior, the team will mute #cro-prod-health. Examples of intended behavior: an empty coupon field on SUB (`g2`), the $0 guarantee line (`g3`), NC gifts arriving at $0 with no visible code (`nc41-3`), and the $4.99 1-pack OTP shipping on pages outside the free-shipping list (`eg41-3`, `nc41-6`). "Which check failed" and "expected vs. actual" point to wanting precise, low-noise alerts.

## Expectations

Items marked *(interpretation)* go beyond the literal text.

- **Coverage:** every pack, and both OTP and SUB, as stated. Every live offer *(interpretation)*. For EG41QGP that is at least 6 carts per page variant, plus the page-specific rules (bof/bof-gifts/redesign free shipping, otp-gifts exceptions).
- **Expected values come from an authority, not from the monitor's memory:** the offers catalog for prices and plans, and the intents registry for what's intended ([README](../README.md#read-first)).
- **Checks at the code level:** each relevant code is active, inside its date window, under its usage limit, and applied (not just present) in the cart.
- **Browser layer stops before payment** and never submits an order. The goal is to keep the monitor's own side effects to a minimum.
- **A Slack message per failure,** with the check name, the expected vs. actual value, and the cart it was testing, as stated. Enough detail to reproduce without re-running the monitor *(interpretation)*.
- **Silence when healthy** *(interpretation, implied by the failure-only message format)*.

## Tensions to resolve before designing

These don't reject the idea. They are gaps between what it intends and what the idea text or the workspace rules allow.

1. **Cadence is inconsistent.** "Pricing every 15 minutes" conflicts with "*Every Hours* — checks pricing". The hourly browser layer is clear. The pricing layer needs one number.
2. **The daily test order conflicts with the standing rule.** Both the registry `testingProtocol` and [AGENTS.md](../AGENTS.md) say "never complete an order". A real order also counts against discount usage caps (the thing layer 1 watches). It could also trigger fulfillment, inventory changes, marketing flows, a subscription contract, and revenue or analytics entries. It would need a payment method and a cancel/refund path. The layer is undescribed. Running it needs an explicit exception from the funnel owner, or a way to prove the same thing without a real order.
3. **Production vs. staging.** Production allows read-only page loads only. API-built carts avoid funnel pixels (GA4, Meta, Intelligems) but still create real carts in the live store. The browser walk would create carts too, possibly with a test address or email that feeds abandoned-checkout flows. Staging parity is still open, covering bundles, offer configuration, experiments, and checkout behavior, and whether staging uses the production store at all ([open questions](../README.md#open-questions)).
4. **The API layer tests the store, not the funnel.** A cart built from the "correct" codes checks Shopify's configuration. It would not have caught either real bug found so far, because both lived in the page's cart builder (missing code, wrong merchandise after a rapid switch). Only a browser walk that starts from the funnel page and uses its buttons covers the funnel-to-cart handoff. The idea doesn't say whether the hourly walk starts from the funnel or from a pre-built cart. Even a funnel walk would miss the rapid-switch race unless it deliberately reproduces the click timing and cart history ([timing](../purchase-validation.md#a-second-bug-rapid-pack-reversal-can-use-the-wrong-merchandise)).
5. **Where "expected" comes from.** The offers catalog returned 401 on September 24. Until access is resolved, expected values would have to come from somewhere else, like the registry or a maintained copy, and that copy can drift whenever marketing changes an offer.
6. **Shipping needs an address.** A "free shipping" result only means something once delivery options are revealed for an address. For QA that address is 100 Example Ave, Gray ME 04039.
7. **Not every benefit is a code.** NC gifts come from a checkout function (`nc41-3`), and automatic discounts don't appear as codes. A check that only looks at codes would miss those or misread them.
8. **The SUB check scope is undefined.** The idea checks discount, shipping, and total. It doesn't say whether it should also verify the selling-plan ID and the renewal price (MSRP, `g2`), which `g1` also covers.
9. **Possible overlap with the existing health bot.** The #cro-prod-health bot already ranks and checks pages ([source review](../README.md#september-24-source-review)). Whether its checks reach checkout is unknown. If they do, this check should feed that bot or clearly own checkout, so the team doesn't get two alert streams for one incident.
10. **Discount health data may not be reachable.** The idea assumes the API can report each code's status, end date, and usage count against its cap. Someone needs to confirm the credentials exist and allow reading that.
11. **Monitor failures vs. checkout failures.** Bot verification walls, timeouts, rate limits, and staging hiccups have already blocked runs ([result](../purchase-validation.md#result)). The alerts have to tell "the monitor couldn't check" apart from "checkout is wrong", or false alarms return.
12. **Automatic Slack posting needs authorization.** Nothing in this workspace authorizes external writes ([README](../README.md#read-first)). An unattended poster to #cro-prod-health needs explicit approval first.
