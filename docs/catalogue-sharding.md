# The indicator catalogue: how it is split before it has to be

The catalogue is one file today (`indicators-catalogue.json`, 555 KB for 784 rows). The
measured target is 11,730 rows. At the current 709 bytes a row that is about **8.3 MB in one
file** - seven times the whole home page budget - and every visitor would pay for all of it to
read the first screen.

This is the shape it moves to, decided now so the code that reads it does not have to be
rewritten under pressure. **It is implemented when the catalogue passes 1,000 rows.** Below
that, one file is still the smaller total: a shard manifest and twenty small files cost more
in requests than they save in bytes.

## The shape

```
indicators-catalogue-index.json     the only file the page needs first   ~15 KB
catalogue/0001.json                 rows 1-500      ~350 KB each
catalogue/0002.json                 rows 501-1000
...                                 ~24 shards at 500 rows
```

### `indicators-catalogue-index.json`

```json
{
  "schema": "catalogue-index-v1",
  "generated_at": "2026-12-24T06:10:00Z",
  "rows_total": 11730,
  "shard_size": 500,
  "counts":          ["the five counters the header prints"],
  "categories":      ["the ten categories with their counts"],
  "verdict_counts":  ["daily / intraday / cannot"],
  "grade_counts":    ["the seven grades"],
  "first_rows":      ["the first 20 rows in full, so the first screen draws from the index alone"],
  "shards": [
    { "file": "catalogue/0001.json", "from": 0, "to": 500, "bytes": 351232,
      "grades":   { "ممتاز": 3, "جيد جدا": 41 },
      "verdicts": { "daily": 180, "intraday": 90, "cannot": 230 } },
    { "file": "catalogue/0002.json", "from": 500, "to": 1000 }
  ],
  "order": "0001,0002,..."
}
```

### `catalogue/NNNN.json`

```json
{ "schema": "catalogue-shard-v1", "from": 0, "to": 500,
  "rows": ["the same row objects the single file carries today"] }
```

## How the page reads it

1. **First paint** from the index alone: the counters, the categories and the first 20 rows.
   Nothing else is requested.
2. **Paging or scrolling** past the first 20 asks for the shard that covers the rows about to be
   shown - one request, 350 KB, only when the reader gets there.
3. **Sorting** by grade or verdict uses the per-shard `grades` / `verdicts` counts already in the
   index to decide which shards to fetch, in order, and fetches them as the reader scrolls. A
   sort that needs every shard (by name, across the whole catalogue) is offered as a search
   instead: typing three characters narrows the set before anything is fetched.
4. **Filtering** by category reuses the same per-shard counts: a shard whose counts are zero for
   the chosen category is never requested.

## Rules the build must keep

- **One source of truth.** `indicators-catalogue.json` stays the file the pipeline writes. The
  shards are derived from it by the build step, never edited by hand, and the derived set is
  written in one run or not at all (write to a temp directory, then replace).
- **Byte-identical rows.** A row in a shard is the same object as the row in the source file; no
  field is dropped, added or rounded by the split. The build refuses to publish if the shards
  reassembled differ from the source.
- **The index carries counts, never rows beyond the first screen.** If the index starts growing
  a copy of the data, it has become the single file again with extra steps.
- **Every shard is addressed by position, not by content**, so a row moving between shards is a
  rebuild, not a migration.
- **The budget check still applies.** `scripts/page-budget.mjs` measures the home page; the
  catalogue tab gets the same treatment when it ships: a first-screen budget of its own.

## When

| rows | shape | why |
|---|---|---|
| 1,000 or fewer | one file | one request beats a manifest plus shards |
| 1,001 to 11,730 | index + 500-row shards | the index is a few KB; a shard is one screenful of scrolling |
| beyond | index + shards, shard size tuned to keep each under 350 KB | the shard size follows the row size, not the row count |

The trigger is a count, not a date: the build reads `rows_total` and writes the split form from
the run that crosses 1,000.
