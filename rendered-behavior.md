# Rendered behavior inspection

> **September 29, 2026 note:** [Current reconciliation](README.md#status-as-of-2026-09-29) uses registry v2026-09-29.4 and a catalog snapshot. Upstream Offer QA now implements page/screenshot audits; this workspace still has no monitor or approved baseline. Percentages, gifts, FrontrowMD visibility and sticky-bar source have changed since this inspection; the rendered measurements below remain September 17 observations.

> **Status update (2026-09-24):** Historical September 17 production inspection with cart writes blocked, annotated against registry **v2026-09-22.1**. Future interactive checks must use staging. See [README](README.md) for the protocol, reconciliation, and later production-cart findings; no monitor or approved baseline exists.

Inspected September 17, 2026, approximately 21:45–21:52 America/Los_Angeles. Scope: step 1 only, inspecting rendered desktop/mobile behavior of the two pages in [page-map.md](page-map.md). No implementation or recurring monitoring was started.

## Method and limits

- Desktop: 1440 × 1000. Mobile: 390 × 844, touch/mobile emulation, device scale factor 1. These are inspection sizes, not approved monitoring settings.
- Successful interaction runs used Chromium 134.0.6998.35. The newer installed Chromium build repeatedly crashed with SIGILL, including after nonessential third-party scripts were blocked. The older build completed the checks. The crash is an inspection-environment finding, not an established website defect.
- Browser contexts blocked service workers, all non-read requests except explicitly identifiable GraphQL queries, and commerce navigation. Shopify cartCreate requests from preloading and CTA clicks were intercepted and aborted. Nothing was mocked as a successful Shopify response.
- Consequently, tracking failures and the checkout error dialog caused by blocking are not production failures. This pass does not verify Shopify prices, discounts, cart contents, successful checkout, or behavior after successful cart creation.
- Screenshots are evidence only, not approved baselines. They capture particular scroll positions; a fixed header covering content during scrolling is not by itself a layout defect.
- Mobile results are Chromium emulation, not physical iPhone/Safari testing. H.264 video playback is unsupported by this installed Chromium build: canPlayType returned an empty string for avc1 MP4. Playback remains unverified.

## Confirmed behavior

| Area | Desktop | Mobile |
|---|---|---|
| Initial rendering | Both pages loaded; no document-level horizontal overflow at 1440px | Both pages loaded; no document-level horizontal overflow at 390px |
| Article comparison image | Drag changes the image split | Drag changes the image split in mobile emulation |
| Article main CTA | Navigates to https://deals.beautyco.example/eg41-bof | Same destination |
| Article sticky CTA | Hidden by the inspected desktop styling | Appears mid-page, hides at top/bottom; click reaches /eg41-bof |
| Article date | Replaced with September 16, 2026 during this inspection; yesterday is intended (`eg10-1`) | Same |
| Empty quiz submission | Remains on concern selection | Same |
| Quiz recommendations | Selecting 1, 2, or 3 concerns selects the matching pack in both buyboxes; recommendation changes are intended (`g8`) | Same |
| Editing quiz | Change-concerns control returns to selection; adding concerns updates recommendation | Same |
| Pack selection | All three pack cards work from either buybox; both selections stay synchronized | Same |
| Purchase-mode toggle | Switching to one-time from the first buybox updates both; switching back from the second updates both | Same |
| Accordions | All six triggers changed expanded state | Same |
| Ingredients modal | Opened from both buyboxes and closed successfully | Same; content fits the inspected mobile viewport |
| Product galleries | Selecting the third thumbnail changes the main image in each gallery | Same |
| Offer comparison sliders | Both respond; root --pos changes on drag | Both respond to emulated touch gestures, reaching 75% |
| Customer-review anchor | Scrolls to the loaded reviews section | Same |
| Video carousel | Four cards displayed together; arrow navigation hidden | Next arrow advances active slide |
| Video play/pause | Controls change paused state, but no decoded playback verified | Same |
| Offer sticky bar | Hidden by desktop styling | Visible farther down the page; hidden near buyboxes |
| Offer back-to-top | Hidden with desktop sticky bar | Click returns to scrollY 0 and hides sticky bar at the buybox |
| Two checkout CTAs | Each attempts cart creation; blocked by inspection harness | Same |
| Upsell modals | Remained closed through inspected interactions and blocked checkout attempt | Same |

Both buyboxes shared the selected pack and purchase mode throughout the tested transitions. This is UI synchronization evidence, not verification of resulting Shopify line items. Only the 1-, 2-, and 3-concern paths were exercised; all possible concern combinations were not enumerated.

## Findings requiring care in interpreting the results

1. **Upsells are not confirmed as active.** The anti-wrinkle and extra-eye-gel modal sheets remained aria-hidden=true. The checkout attempts reached cartCreate without opening an upsell. Since cart writes were blocked, this does not establish what happens after a successful cart response. No hidden controls were forcibly activated.
2. **Sticky controls have viewport and scroll conditions.** A desktop click timeout on a hidden sticky link is not a broken visible CTA. The offer bar was also hidden at an initial mid-page test point overlapping a buybox; a later test at 70% scroll showed the bar and confirmed back-to-top behavior.
3. **The initial slider probe measured the wrong element.** It compared inner HTML and reported no change, but the slider updates its root CSS variable. Follow-up measurements of --pos confirmed interaction. Treat followup/final-check evidence as superseding these exploratory results.
4. **Modal container geometry alone is misleading.** The first inspection's visibleUpsells count used checkVisibility without opacity checking. It does not mean the upsells were open. Modal-sheet aria-hidden state and screenshots are the relevant evidence.
5. **Video playback is inconclusive.** After a 10-second wait, the inspected video had currentTime=0 and readyState=0 despite paused=false. The installed browser lacks H.264 capability. Do not label the site videos broken from this result.
6. **Background endpoint errors exist.** Read requests to https://deals.beautyco.example/cart.js and /cart.json returned 404 in both follow-up viewport runs. The tested UI still functioned. Some exploratory runs also emitted an Unauthorized error whose source was not established. A later captured Failed to fetch stack came from a tracking sendTrackRequest, consistent with deliberately blocked writes. This is not a clean unrestricted-console audit.
7. **Yotpo review content is dynamic; hero counts are static marketing copy (`g10`).** The Yotpo section rendered live review text, ratings, reviewer images, and an AI-generated summary. These were observed but not subjected to submission, helpful-vote, or review-writing actions.

No confirmed blocking defect was established in the tested page controls. This is not a claim that the pages match an approved visual baseline or that every browser and purchase path works.

## Evidence

All files are in discovery-evidence/ beside this document.

Representative screenshots:

- Article desktop/mobile: article-desktop-rendered.png, article-mobile-rendered.png.
- Quiz results: offer-desktop-quiz-3.png, offer-mobile-quiz-3.png.
- One-time/subscription display: offer-*-one-time.png, offer-*-subscription.png.
- Ingredients modal: offer-mobile-ingredients-1.png.
- Galleries and lower sections: offer-*-section-0.png through section-4.png.
- Comparison sliders: offer-*-comparison-0.png and comparison-1.png.
- Video layout: offer-desktop-videos.png, offer-mobile-videos.png.
- Mobile sticky control: offer-mobile-sticky-visible.png.

Machine-readable observations:

- article-{desktop,mobile}-interactions.json: render, comparison, scroll visibility, navigation.
- offer-{desktop,mobile}-interactions.json: quiz, selection synchronization, modes, accordions, modal, gallery, checkout interception. Includes exploratory failures explained above.
- offer-{desktop,mobile}-followup.json: corrected slider measurements, sticky scroll positions, section inspection, error stacks and HTTP failures.
- offer-{desktop,mobile}-final-check.json: longer video observation and successful mobile back-to-top check.

Boundary of this September 17 pass: no Shopify purchase validation, approved check specification, baseline approval, hourly runner, deployment, or Slack notification. The subsequent [September 18 purchase validation](purchase-validation.md) created production carts; its findings and future staging-only rules are reconciled in [README](README.md). No monitoring implementation has since been created.
