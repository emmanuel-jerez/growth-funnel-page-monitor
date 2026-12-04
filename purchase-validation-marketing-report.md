# Purchase experience review: Beauty Co. offer page

> **September 29, 2026 update (no new purchase tests):** [Registry v2026-09-29.4 and catalog comparison](catalog-snapshots/2026-09-29/comparison.md) supersede the current-intent/access statements below. Catalog access is resolved, and the recorded eg41-bof prices, plan/variant IDs and price-only basis match the build’s expected facts. This does not validate today’s checkout. The historical 66% claim was intended then; current 3/2/1 S&S copy is 67/64/20, with 67/64 subscription card pins on bof. Lip gloss replaced towels September 28; bof has no Value pill and redesign shows $84 Value. The $0 guarantee remains intended. Checkout/preloader logic is unchanged through origin/main: reproduce rapid switching and verify actual $0 shipping on staging before closing either follow-up. All test results and September 24 interpretations below are retained as dated history.

**Tested September 18, 2026; status updated September 24, 2026.** Offer: https://deals.beautyco.example/eg41-bof. This historical production review is reconciled with marketing/platform intent in [registry v2026-09-22.1](intents/funnel-intents-2026-09-22.1.json). See [README](README.md) for the current handoff and testing rules.

## Overall assessment

The **only open purchase bug is rapid switching that sends the wrong pack to checkout**. The other purchase follow-up is to **confirm fresh 1-pack one-time carts actually ship free as promised**. Free shipping is intended; no address was entered, so the historical tests do not establish whether a customer would be charged shipping.

**September 24 update:** a fix shipped September 21 appears to add free shipping to new 1-pack one-time carts; to be confirmed on staging. The same rule was extended to the redesign September 22. This comes from reading the current page script, not from new checkout tests.

The 66% purchase-button claim, marketing gift values, and recurring $0 guarantee are **confirmed intended by marketing/platform (registry v2026-09-22.1)**. They are not purchase bugs. The measured prices and plans match the registry, but independent comparison with the offers catalog remains blocked by access requirements. This is not a full purchase sign-off.

## What was checked

Both purchase sections were tested with 1-, 2-, and 3-packs as subscriptions and one-time purchases: **12 combinations**. Every cart had the selected product, purchase type, expected product subtotal, and free merchandise. The original checker recorded 11/12 passes because it expected no codes on 1-pack one-time; that expectation is superseded by the intended free-shipping policy.

- All six upper-section checkout summaries were visible and showed the expected product subtotal.
- All six lower-section paths reached checkout links, but Shopify connection verification blocked the summaries. Their carts were checked separately.
- No unexpected merchandise or additional upsell step appeared.
- The expanded study completed **80 destination-cart tests**: 72 matched the intended merchandise and subtotal; eight rapid-switch tests did not.

These runs used production before the staging-only protocol was communicated and created real anonymous carts. No order was placed. **All future interactive testing moves to staging**, using the internal paths and shipping test address in [README](README.md#read-first). The preserved harnesses hardcode production and must not be run as written.

## Confirmed first-order prices and extras

Amounts are US dollars after product discounts, **before tax and shipping**. These measured prices match `eg41-1`; they are not final charges or an independent catalog check.

| Offer | Subscription: first order | Subscription extras | One-time purchase |
|---|---:|---|---:|
| 1-pack | $23.99 | Free guarantee | $29.99 |
| 2-pack | $39.98 | Free guarantee, towels, neck cream, and mystery gift | $55.98 |
| 3-pack | $50.97 | Free guarantee, towels, neck cream, and mystery gift | $77.97 |

One-time carts on the tested page contained only the selected pack, with no subscription, gifts, or guarantee (`g4`). Subscription gift eligibility matches `eg41-2`; the guarantee matches `g3`.

Plans listed delivery every 30 days at renewal product prices of **$29.99 / $59.98 / $89.97** for 1-/2-/3-packs. No subscription was created or renewed. Shipping discounts were accepted for subscriptions and 2-/3-pack one-time carts, but no address-specific rates were checked.

## Issues to resolve

### Prevent rapid switching from sending the wrong pack to checkout

In both purchase sections, selecting 1-pack one-time, switching to 2-pack, waiting about 0.9 seconds, returning to 1-pack, and immediately clicking checkout produced a **2-pack cart at $59.98** while the page showed **1-pack at $29.99**. An earlier background cart update was still running.

This occurred in **8/8 paused reversals**, including six repetitions against the newer page script. Second cart reads confirmed that the wrong pack persisted. Two immediate reversals without the pause kept the correct pack. These counts describe controlled tests, not customer failure frequency.

**September 24 source review:** no change was found in the checkout and background-cart timing logic between `6336da1` and `c875753`. This remains a bug under `g1`, with no intent permitting it. Reproduce on staging, then ensure checkout matches the customer's latest selection before using the cart. See the [technical study](purchase-validation.md#expanded-shipping-pattern-study).

### Confirm fresh 1-pack one-time carts actually ship free as promised

Wren confirmed that 1-pack one-time free shipping was always intended on eg41-bof, initially without a callout to encourage larger packs. The callout was added September 18. The 11:28 PDT page-script change matches that rollout, inferred from its timing and its free-shipping display exception for eg41-bof and eg41-bof-gifts. The specific deployment match was not confirmed; see the [thread and reconciliation](README.md#status-as-of-2026-09-24). Registry `eg41-3` also covers eg41-bof-gifts and eg41-redesign.

In the September 18 tests, reused carts kept an accepted free-shipping code, matching the intended benefit. Other inherited subscription, guarantee, or multi-pack discount codes were inactive and changed no price. Fresh 1-pack one-time carts had no shipping code even when the page promised free shipping. **September 24 clarification:** the current script adds a free-shipping discount code to new 1-pack one-time carts on bof, bof-gifts, and redesign. That answers how the benefit is supplied; the actual shipping rate still needs a staging check.

Compare fresh and reused staging checkouts with the test address in [README](README.md#read-first). **The old blanket code-clearing recommendation is superseded:** the current list now includes the intended free-shipping code on these pages. Keep that benefit when updating discounts. An older cleanup gap remains on other pages where no codes should apply; historically retained inactive codes changed no price. See the [revised technical guidance](purchase-validation.md#proposed-correction).

## Confirmed intended by marketing/platform

These classifications use **registry v2026-09-22.1**:

- **“66% Off First Order” (`eg41-7`):** eg41-bof intentionally uses 66/66/20 across the 3-/2-/1-pack subscription line. The measured product-only savings were about 43% and 33% for 3-/2-packs; that does not make the marketing line a bug. The 67% banner is marketing-owned (`g7`). Independent catalog comparison remains pending.
- **Gift values (`eg41-6`):** the recorded $10 mystery-gift and towels tiles are marketing reference values, not Shopify cart prices. Shopify showed $5/$0 base prices and both gifts were free to the buyer. The registry says eg41-bof keeps its own tile values and “$69 Value”; no new tile measurement was made.
- **Recurring $0 guarantee (`g3`):** a free guarantee line accompanies every subscription. Its recurring presentation is intended; no paid guarantee charge was found. Clearer wording could be suggested to the team, but this is not a bug or a request to remove the line.

## Recommended next steps

Reproduce the wrong-pack bug on staging and confirm a $0 shipping rate for fresh versus reused 1-pack one-time carts on bof, bof-gifts, and redesign before closing the shipping follow-up. Prepare confirmed bug findings for **#cro-prod-health** (`C0EXAMPLE06`), where the health bot triages; obtain user confirmation before posting to Slack or any external service. Then proceed with the monitoring work described in [README](README.md#next-steps).

Final shipping, tax, payment, fulfillment, subscription creation/renewal, customer-specific discount eligibility, and lower-section rendered checkout remain unverified. The new `eg41-redesign`, rolled out September 21, has never been functionally tested here. A September 24 HTTP 200 does not establish checkout correctness. Offers-catalog comparison is also outstanding. Never complete an order during QA.

Source: [Detailed purchase validation and supporting evidence](purchase-validation.md).
