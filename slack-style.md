# Slack message style

Set 2026-09-29 by Emmanuel from their revision of the Eye Gel check-up. Follow it for every Slack message drafted from this workspace. Drafts are for Emmanuel to paste. Posting still needs their confirmation.

## Rules

- Write in first person ("I found", "my testing").
- Write numbers as digits: "1 real problem", "10 of my 10 tries", "about 1 second".
- Use plain text with no Slack markup: no `*bold*`, `_italic_` or `~strike~`.
- Start with a title line. Put an ordinal date in the title ("September 29th"). Body dates stay plain ("September 18").
- Put "In short:" on its own line. Follow it with 1 or 2 short sentences, each on its own line.
- Put a blank line between sections. A section heading is a plain line, optionally followed by an emoji (`:white_check_mark:`, `:warning:`, `:information_source:`).
- Start bullets with `•`, in the form "Label: sentence." or "Short claim. Explanation."
- Write for marketers. Keep only what affects customers, revenue, or their data. Leave out:
  - dev-team status and code history ("this was broken on … and has since been fixed", "the code hasn't changed")
  - tooling internals (Offer QA, Slack gates, checkers)
  - open questions for developers, and next steps
  - reassurances nobody asked for ("no orders were placed")
- Hand the draft over in a code block so it can be copied as-is.

## Reference example

```
Eye Gel offer check-up: September 29th

In short:

Prices, discounts and free shipping are working as advertised. 
I found 1 real problem: a shopper who changes their pack choice quickly can reach checkout with the wrong pack and a higher price.


What's working :white_check_mark:
• Prices are correct. Every price I recorded on September 18 matches the official offer settings for the Eye Gel offer, for both one-time purchases and subscriptions.
• Free shipping on the 1-pack works. On the main offer page, the gifts version and the new redesign, a 1-pack one-time purchase shows shipping as $4.99 FREE at checkout.
• The recent offer changes are on purpose. The new percentages (67% off the 3-pack and 64% off the 2-pack on subscriptions), the Lip Gloss gift replacing the towels, and the "$84 Value" label on the redesign are all intended. None of them are errors.

The problem to fix :warning:
A shopper can end up at checkout with a 2-pack when they chose a 1-pack.
• How it happens: the shopper picks the 1-pack, clicks the 2-pack, then switches back to the 1-pack within about 1 second and clicks checkout right away.
• What they see: the page shows the 1-pack at $29.99, but checkout contains the 2-pack at $55.98.
• How reliable it is: it happened in 10 of my 10 tries today, on desktop and mobile, in both "buy" sections of the page. It also happened 8 of 8 times on September 18.
• Why it matters: a shopper who doesn't notice pays nearly double what they chose. That risks complaints, refunds and chargebacks, and a shopper who does notice may leave instead.
• How often real shoppers hit it: unknown. It needs fast clicking, so it's probably uncommon, but it is reliable when it happens.

Good to know :information_source:
• My testing left 19 abandoned carts in the store from today, marked with the name "QA Test" and a Maine address. I didn't enter any emails or phone numbers, so no follow-up messages go out. They may show up in abandoned-cart numbers.
```
