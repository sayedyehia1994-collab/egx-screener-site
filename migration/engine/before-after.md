# v2 scoring — before and after (the decided configuration)

Session 2026-12-24, the same 245 scored names as the frozen baseline. **Nothing has been applied to the platform.**

Decided 2026-12-25: **home = option A** (section first, then the score), **score = option C** (concept cap with the grade weight inside), **selection unchanged** (the count cut, 10 of 12).

## The rule as applied

- 100 points, split equally between the 12 concepts that have members: **8.33 per concept**.
- inside a concept a rule keeps its **measured grade weight**, and the concept total cannot pass its cap.
- a rule with no concept scores **0**.
- `weight_source: structural_placeholder` — the equal split is a placeholder until each concept has a measured weight (`evidence_weight`, null today).

| concept | members | cap | grade weight inside |
| --- | --- | --- | --- |
| اتجاه | 87 | 8.33 | from the criteria grades |
| زخم | 38 | 8.33 | from the criteria grades |
| مستويات | 26 | 8.33 | from the criteria grades |
| حجم | 13 | 8.33 | from the criteria grades |
| نماذج | 13 | 8.33 | from the criteria grades |
| تقلب | 11 | 8.33 | from the criteria grades |
| اختراق | 11 | 8.33 | from the criteria grades |
| نسبي | 6 | 8.33 | from the criteria grades |
| تنعيم | 6 | 8.33 | from the criteria grades |
| رجوع للمتوسط | 5 | 8.33 | from the criteria grades |
| دايفرجنس | 1 | 8.33 | from the criteria grades |
| توقيت الجلسة | 1 | 8.33 | from the criteria grades |

Ceiling today: **41.67 of 100** over 5 concepts (breakout, momentum, relative, trend, volume).

## The home list, name by name (option A applied)

| # | old | new (A) | v2 score | raised by |
| --- | --- | --- | --- | --- |
| 1 | AMPI | 1 | 8.75 | اتجاه 2.50 |
| 2 | KABO | 4 | 7.50 | نسبي 2.25 |
| 3 | MMAT | 3 | 7.75 | اتجاه 3.50 |
| 4 | SUGR | 2 | 10.50 | نسبي 3.25 |
| 5 | TWSA | 5 | 7.25 | اتجاه 3.50 |
| 6 | MENA | 6 | 6.25 | اتجاه 2.50 |
| 7 | ACAP | 11 | 1.50 | حجم 1.00 |
| 8 | AMER | 7 | 5.25 | اتجاه 2.75 |
| 9 | EGSA | 8 | 5.00 | اتجاه 2.00 |
| 10 | MOIN | 9 | 4.25 | اتجاه 1.75 |
| 11 | ZMID | 10 | 3.25 | حجم 1.50 |

old: `AMPI KABO MMAT SUGR TWSA MENA ACAP AMER EGSA MOIN ZMID`

new: `AMPI SUGR MMAT KABO TWSA MENA AMER EGSA MOIN ZMID ACAP` — 7 of 11 move, the confirmed-breakout block stays on top.

## The indicators tab

| | first eight |
| --- | --- |
| legacy | SNFC SUGR ICFC ZEOT ARAB ETEL AJWA AIFI |
| v2 (applied) | SNFC ICFC SUGR AIFI AJWA ARAB ETEL ZEOT |

**190 of 245** names change position. Same eight at the top, different order.

| name | old | new | moved | raised by |
| --- | --- | --- | --- | --- |
| APSW | 228 | 215 | +13 | اتجاه 0.75 |
| CFGH | 229 | 216 | +13 | اتجاه 0.75 |
| EGAL | 117 | 105 | +12 | حجم 1.50 |
| UTOP | 104 | 116 | -12 | نسبي 1.50 |
| BONY | 154 | 142 | +12 | نسبي 1.00 |
| EAST | 155 | 143 | +12 | نسبي 1.00 |
| CIEB | 180 | 168 | +12 | نسبي 1.00 |
| PRCL | 142 | 153 | -11 | نسبي 1.00 |
| ADIB | 192 | 182 | +10 | نسبي 1.00 |
| EITP | 245 | 235 | +10 | — |

## Who enters and who leaves

- **Home: nobody.** Same 11 names, new order.
- **Indicators tab: nobody.** The cut is still the count of conditions, 10 of 12.
- **An option, not applied:** publishing the first 15 by score would add **EFIH, FAIT** and remove **nothing**.

## Sensitivity: does the order depend on the weight rule?

Yes. The same cap, three rules for what one rule is worth:

| scheme | first eight |
| --- | --- |
| the concept cap split by member count (the first rule) | SNFC ICFC SUGR AIFI AJWA ARAB ETEL EFID |
| every rule inside a concept worth 1, capped per concept | SNFC AIFI AJWA ARAB ETEL ICFC SUGR ZEOT |
| the rule keeps its measured grade weight, capped per concept (applied) | SNFC ICFC SUGR AIFI AJWA ARAB ETEL ZEOT |

| between | names that move |
| --- | --- |
| per member vs grade | 222 of 245 |
| equal per rule vs grade | 219 of 245 |
| per member vs equal per rule | 230 of 245 |

the ranking is sensitive to the weight rule: 222 of 245 names sit in a different position between the member-count split and the grade weight. The order is not a property of the data, it is a property of the rule, which is why the rule is written down and versioned.

