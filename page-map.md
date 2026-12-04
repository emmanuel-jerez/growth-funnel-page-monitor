# Live funnel page map — discovery only

> **September 29, 2026 note:** The [catalog comparison](catalog-snapshots/2026-09-29/comparison.md) resolves the catalog-access gap and confirms historical EG41 prices/IDs against build expectations. Current registry v2026-09-29.4 replaces towels with lip gloss and supersedes the prior percentages/gift-value copy. The wiring and observations below retain their September 17–24 scope; no current page or cart was tested.

> **Status update (2026-09-24):** Historical September 17 production read-only discovery, now annotated against registry **v2026-09-22.1**. No monitor exists. See [README](README.md) for the reconciliation, staging-only interaction rules, internal staging paths, and untested redesign.

Follow-up: [rendered desktop/mobile behavior inspection](rendered-behavior.md). The notes below describe the earlier HTML/script discovery; the follow-up records subsequent browser observations.

Inspected September 17, 2026 (Los Angeles). Scope: read-only HTTP retrieval of live HTML and relevant deployed JavaScript, compared with the local headless-funnel repository. Both requested pages, the offer alias, and the two page-specific bundles returned HTTP 200. No browser interactions, carts, Shopify price queries, baseline creation, or monitoring setup were performed. Markup presence does not establish runtime visibility or successful interactions.

## Routing and scripts

- https://deals.beautyco.example/eg10-main-shopify resolves internally to /bridge/eg10-main-shopify. Its inline loader requests https://cdn-wf.beautyco.example/js/bridge/li04.js and /core/os-sdk.js.
- Article CTA #main-cta and sticky [data-cta="sticky"] both link to https://deals.beautyco.example/eg41-bof, without a discount query parameter. The deployed li04.js records the CTA event and navigates to its href after 300 ms.
- https://deals.beautyco.example/eg41-bof served successfully at that URL during the September 17 inspection; embedded routing metadata resolved it to /offers/eg41-bof.
- https://deals.beautyco.example/offers/eg41-bof loads https://cdn-wf.beautyco.example/js/offers/eg41-quiz-gift-pack.js, offer code EG41QGP. The alias loads the same script. This corrects the earlier filename-based inference that EG41BOF controls this page.
- Local counterparts: headless-cdn/src/js/bridge/li04.js, src/js/offers/eg41-quiz-gift-pack.ts, src/data/offer-configurations.ts (EG41QGP), src/utils/shopifyCheckout.ts, src/utils/shopifyConfig.ts.
- Both pages include font loaders, Alia, Intelligems, a hosted quiz engine loader, and shared SDK loading. BOF additionally includes global/li.js, Swiper, GSAP/ScrollTrigger, and Yotpo. Intelligems script presence alone is not evidence of an active experiment. Later purchase runs observed `/eg41-flip-game` redirects; registry `g11` confirms split-test redirects are intended.

## Article page

Sections in document order: headline/byline/introduction and draggable before/after image; five numbered editorial sections (technology, full-face use, application, value, brand); offer CTA block; sticky CTA; legal footer.

Controls: draggable comparison image; two offer navigation CTAs; privacy policy, terms, and privacy-preferences links. Privacy preferences initially points to the privacy page; shared scripts could augment that behavior.

The byline date is dynamic: deployed li04.js replaces it with yesterday's date, intended under `eg10-1`. Its sticky bar is configured for 15–90% scroll progress unless overridden by element attributes. No direct cart creation is wired by li04.js, matching `eg10-1`. The article advertises 67%, the intended marketing-owned EG banner percentage (`g7`); independent offers-catalog comparison remains pending (`g1`). The HARK-REDO content served under the historical eg10-main-shopify slug is intended (`eg10-2`).

## BOF offer page

September 24 intent context: gifts locked before the first-buybox quiz and unlocked by default in the second buybox are intended (`g5`). The gift date rolls to today + 2 days (`g6`); the urgency timer is per visitor, not a real sale deadline, and the EG 67% banner is marketing-owned (`g7`). These rules explain intended display behavior without establishing new rendered measurements.

Document sections: first product gallery and quiz/buybox (#main-offer); result imagery/testimonial and video carousel; before/after slider; consumer-results statistics; comparison table; image/media section; dermatologist endorsement; second gallery/buybox (#main-offer-2); educational copy; ingredients modal; back-to-top bar; customer reviews (#reviews-section); two upsell modal structures; legal footer. Some structures may be hidden until interaction.

Controls found in markup:

- Five concern choices; quiz submit [data-qz-submit]; edit [data-qz-edit].
- Six package cards: 1/2/3-pack choices in each buybox, [os-element="card"][os-option].
- Two checkout CTAs [data-action="submit"], and two subscription/one-time toggles [data-qz-mode-toggle].
- Six benefit/ingredients/how-to-use accordion triggers; two ingredients-modal openers and a close button.
- Product galleries/thumbnails, carousel arrows, video controls, and two before/after slider structures.
- Two review anchors, a back-to-top link, and three legal/privacy links.
- Two upsell modal structures (anti-wrinkle cream and extra eye gel), each containing accept, decline, close, and gallery controls. Their activation is unconfirmed: the mapped offer script goes directly to Shopify checkout and contains no data-upsell-accept binding. Do not assume these are active purchase steps.

## Purchase wiring found in local source and deployed offer bundle

Default: 3-pack, subscription. Both buyboxes use shared offer selection logic. Checkout uses a preloaded or newly created Shopify cart and navigates to the returned checkoutUrl; there is no fixed checkout href. Configured Shopify store: beautyco.myshopify.com. Cart preloading is enabled after approximately one second, so future browser inspection must prevent production cart preloads and use staging for interaction under the [README protocol](README.md#read-first).

| Pack | Product ID | Variant ID | Cart quantity | Subscription plan | Configured first subscription total | Configured one-time total | Configured renewal product total |
|---|---|---|---|---|---|---|---|
| 1 | 8845892059188 | 47890348998708 | 1 | 3790078004 | $23.99 | $29.99 | $29.99 |
| 2 | 8845892681780 | 47890355650612 | 1 | 3790110772 | $39.98 | $55.98 | $59.98 |
| 3 | 8845892780084 | 47890355814452 | 1 | 3790143540 | $50.97 | $77.97 | $89.97 |

These were code-configured amounts in this discovery. The later [purchase validation](purchase-validation.md#prices-and-contents) measured matching Shopify prices/plans, also matching `eg41-1`; independent offers-catalog comparison remains pending. Multi-packs are their own bundle variants at quantity one, not multiple units of the single-pack variant.

September 17 bundle codes: subscription FIRSTORDERDISCOUNT-FP-1PACK/2PACK/3PACK by selected pack, FREE-SHIPPING-FIRST-TIME, and FIRSTORDERDISCOUNT-60DAY. One-time codes: OTPDISCOUNT-2PACK or OTPDISCOUNT-3PACK; 2/3-pack one-time also applies FREE-SHIPPING-FIRST-TIME. A discount query parameter, when present, is appended by the offer script. **September 24 source clarification:** the current builders at `c875753` add FREE-SHIPPING-FIRST-TIME for 1-pack one-time on eg41-bof/bof-gifts (`de6533e`, September 21), extended to eg41-redesign by `1b3cedc` (September 22). The [saved live bundle](source-snapshots/2026-09-24/eg41-quiz-gift-pack.js) contains the same rule. The mechanism is answered; actual $0 shipping still needs staging verification. This map otherwise describes the September 17 bundle. See the [shipping follow-up](purchase-validation.md#discount-state-follow-up).

Subscription 2/3-packs append one each of gift variants 47907688415284 (towels), 48037798346804 (neck cream), and 48292386373684 (mystery gift). All subscription packs append guarantee variant 48079663792180 with selling plan 3667198004. Normal one-time purchases omit these gifts and the guarantee insert. The distinct pathname eg41-bof-otp-gifts enables one-time gifts, but neither requested URL is that pathname. Registry `eg41otp-1` specifies the exception as a free-shipping gift on 2-/3-pack one-time purchases. The tested-page gift and guarantee rules are intended under `g3`, `g4`, and `eg41-2`.

## Limits of this discovery

This establishes HTML structure, loaded-script references, key deployed-bundle values, and code-defined destinations. It does not establish rendered desktop/mobile appearance, script execution success, actual modal activation, successful checkout, discount applicability, or Shopify pricing. No screenshot baselines or expected-check definitions were created. As of September 24, the original raw retrieval directory `/tmp/funnel-discovery` no longer exists. Later rendered evidence remains in [discovery-evidence/](discovery-evidence/).
