# Growth Funnel Page Monitor

## What this is

A workspace that checked whether Beauty Co.'s Eye Gel offer pages send
shoppers to checkout with the right product, price, gifts and shipping. It
holds the findings from September 17 to October 1, 2026, and a reusable
checkout-testing tool called [Checkout Check](checkout-check/README.md).

## Why it exists

A **funnel** is the path a shopper takes: ad → article page → offer page →
checkout. On the offer page, the shopper picks a pack (1, 2 or 3 jars) and
either a subscription or a one-time purchase. The page then builds a Shopify
cart behind the scenes.

If the cart does not match what the page shows, shoppers can be charged the
wrong amount, miss a promised gift or pay shipping they were told was free.
Screenshots and page-text checks cannot catch this, because the problem only
appears in the cart and checkout. This workspace looks there.

## What it produces

- **Findings** about each offer page: what works, what is broken and what is
  still unknown. The main ones are summarized below.
- A **plain-language report for marketing**:
  [purchase-validation-marketing-report.md](purchase-validation-marketing-report.md).
- **Checkout Check**, a tool that runs automated checkout tests on the test
  (staging) site and grades the results.
- **Draft Slack messages** for the team. Nothing is posted automatically; a
  person reviews and sends each one.

## How it works

1. Look up what each page is *supposed* to do. Two sources define this: the
   **offers catalog** (official prices, packs and product IDs) and the
   **intents registry** (marketing decisions, such as "the 1-pack one-time
   purchase ships free").
2. Open the offer page on the **staging** site (a private copy of the live
   site used for testing) in an automated browser.
3. Pick a pack and purchase type, as a shopper would, and go to checkout.
4. Read the real cart and checkout: items, prices, gifts, discount codes,
   shipping and estimated tax.
5. Compare what was observed with what was expected, and record a PASS, WARN
   or FAIL for each check.
6. Write up the results. Real problems are drafted as reports for the team.

The tool never enters payment details and never places an order. On the live
site it only loads pages; it never clicks or adds to cart.

## Main findings (as of October 1, 2026)

Terms used below:

- **OTP**: one-time purchase (not a subscription).
- **Buybox**: the pack-selection area on the page. Some pages have two.
- **Rapid switch**: a shopper changes packs and returns within about a second,
  then clicks checkout right away.

| Finding | Status |
|---|---|
| **Rapid switch on the original Eye Gel offer pages** (eg41-bof family). Page showed 1-pack $29.99; checkout got a 2-pack at $55.98. | **Fixed.** The platform team shipped a fix. It passed 10 of 10 staging tests on September 30. No shopper was confirmed affected. |
| **Rapid switch on pages built on the shared "engine"** (tested on eg41-3pack). Same symptom. | **Open.** Reproduced 10 of 10 times on staging on October 1. The fix above did not cover the shared engine code. All 6 engine pages load the unfixed code on staging and live. With longer pauses before checkout, 4 of 9 tests still got the wrong pack, so no pause length is proven safe. No shopper was confirmed affected; 1 unconfirmed possible case. Not reported yet; the decision is pending. |
| **Free shipping on 1-pack OTP** (eg41-bof, eg41-bof-gifts, eg41-redesign). | **Verified** at $0 on staging with the test address. Other addresses and the live site are not verified. |
| **Free gifts on 2- and 3-pack subscriptions** (lip gloss replaced towels on September 28). | **Verified** on staging: gifts show as FREE with the original price struck through. 1-pack subscriptions show only the eye gel and a $0 guarantee, as intended. |
| **Gifts on eg41-bof-otp-gifts 2- and 3-pack OTP.** Checkout shows 3 free merchandise gifts. | **Open question.** The registry only promises a free-shipping gift. Waiting on the platform team. |
| **One 1-pack renewal plan** charges $26.99 instead of the $29.99 list price. | **Open lead**, not a confirmed billing bug. Needs reconciliation. |
| **ko-1**: after the address step, some older cart reads dropped the lip gloss, guarantee and one discount code, while checkout still showed them FREE. | **Open observation**, not a bug. Could not be reproduced; cause unknown. Recheck only if it happens again. |

Many other page behaviors were confirmed as intended. Examples: the 67%
banner and urgency timer, gifts locked until the quiz, the advertorial's
rolling date, and split-test redirects. See the documents below for details.

**Not tested:** placing real orders, payment, fulfillment, subscription
renewals beyond sampled records, other shipping addresses, other product
families and whether staging fully matches the live site.

## Documents

| Document | What it covers |
|---|---|
| [Marketing report](purchase-validation-marketing-report.md) | Plain-language summary of the September 18 purchase tests |
| [Checkout Check](checkout-check/README.md) | The checkout-testing tool |
| [Page map](page-map.md) | How the pages route shoppers and build carts (September 17) |
| [Rendered behavior](rendered-behavior.md) | Desktop and mobile page behavior (September 17) |
| [Purchase validation](purchase-validation.md) | Detailed September 18 cart and checkout measurements |
| [Checkout Check idea](ideas/03-checkout-check.md) | The original idea and how far the prototype got |
| [Slack style](slack-style.md) | How to write Slack drafts from this workspace |
| [Agent rules](AGENTS.md) | Short rules for AI agents working here |

The older documents are dated records. Their notes at the top say what has
changed since. Some of them link to evidence folders that were removed from
this repository.

---

## For developers

### Testing rules

These rules protect the live store and its analytics.

- **Run interactive flows only on staging**, using internal paths:

  | Page | Staging URL |
  |---|---|
  | Advertorial | https://beauty-co-funnels.webflow.io/bridge/eg10-main-shopify |
  | Original offer | https://beauty-co-funnels.webflow.io/offers/eg41-bof |
  | Redesign | https://beauty-co-funnels.webflow.io/offers/eg41-redesign |
  | Engine page | https://beauty-co-funnels.webflow.io/offers/eg41-3pack |

  Staging aliases such as `/eg41-bof` can return 404.
- **Live site (`deals.beautyco.example`, `amazon.beautyco.example`): read-only
  page loads only.** Offer pages can create a cart without a click, so block
  automatic cart preloads. Do not let staging redirects lead to live-site
  interaction.
- Staging carts are still real anonymous carts on the production-connected
  Shopify store. Keep runs small.
- For shipping rates, use the test address **100 Example Ave, Gray ME 04039**.
  **Never complete an order.**
- Before calling a page stale, reload with `?nc=<timestamp>`. The Webflow CDN
  can serve old pages for minutes after publishing.
- **Do not run the September 17–18 harnesses** referenced in the older
  documents. They hardcode the live site and create real carts.
- **No external writes without the user's confirmation**, including Slack.
  Draft Slack messages per [slack-style.md](slack-style.md).
- Never edit or delete existing evidence (scripts, JSON, screenshots, logs).
  Put new code and runs in new files and directories.

### Sources of truth

- **Intents registry:** fetch
  `https://cdn-wf.beautyco.example/assets/funnel-intents.json` at the start of
  every run. Log its `version` and `updatedAt` beside findings. It is
  hand-maintained and republished on each deploy. Read `knownIssues`: a
  pending decision is not a bug. Its schema URL returned 404 on September 24.
- **Offers catalog:** numeric truth for prices, plans, variant IDs and gifts
  (`https://cdn-wf.beautyco.example/offers-catalog`). Screenshots are
  observations, not numeric authority. Access uses Basic auth user
  `beauty-co-admin` with the BWS secret `OFFER_CATELOG_PASSWORD`, injected only
  through the machine's `bws-secret-run` wrapper. Never print credentials.
- **Upstream source:** the `headless-funnel` repository explains mechanisms
  (how prices, plans, carts and split tests are wired). It cannot prove what
  is deployed, whether staging matches live, what checkout shows after the
  address step, or shopper impact. Cite commit SHA + path.

Behavior that disagrees with the catalog or the intents is a bug, except where
an intent or `knownIssues` entry says otherwise.

### Upstream clone

Upstream source is a separate, gitignored clone at `./headless-funnel`. It is
not tracked here and is absent from fresh clones and new worktrees.

```sh
git clone <headless-funnel repository URL> headless-funnel
git -C headless-funnel fetch
git -C headless-funnel show origin/main:<path>
```

Never add it as an embedded repo or submodule.

### Key code references

- Rapid-switch fix for per-offer scripts: upstream `c6861aa` makes `isSynced()`
  return false while a cart update is in flight.
- Still unguarded: shared `headless-cdn/src/js/offers/engine/cart.ts`
  (unchanged at upstream `7111349`).
- Free-shipping rule: both discount builders in
  `headless-cdn/src/js/offers/eg41-quiz-gift-pack.ts` add
  `FREE-SHIPPING-FIRST-TIME` for 1-pack OTP on eg41-bof, eg41-bof-gifts and
  eg41-redesign (`de6533e`, `1b3cedc`).
- `updateExistingCart` passes `undefined` for an empty discount list, so
  `updateCart` skips clearing codes. This still matters on other EG41 pages
  whose intended list is empty.
- Upstream Offer QA (`headless-cdn/bin/offer-qa.mjs`,
  `.github/workflows/offer-qa.yml`) checks page text and screenshots against
  the catalog and intents. It does not check carts or checkout.

### Open questions

- Does staging match the live bundle, offer config, experiments and checkout?
- Who owns checkout checks: this workspace or upstream Offer QA? Should
  results feed the team's production-health Slack channel?
- What is the intended merchandise-gift scope on eg41-bof-otp-gifts?
- Where is the registry schema?

### Checkout Check

Setup, commands, case format and grading rules are in
[checkout-check/README.md](checkout-check/README.md). There is no scheduler and
no Slack posting.
