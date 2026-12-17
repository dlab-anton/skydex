# Skydex catalog preview

**Can an agent find a planet buried in a 56-object paper when it only knows the planet’s name, host or coordinates?** This demo turns the Git ledger into one file that can be searched offline. It runs on a fork with a fixed snapshot. The Skydex website and publishing workflows are unchanged.

[Download the catalog](https://raw.githubusercontent.com/dlab-anton/skydex/catalog-preview/catalog/v1.jsonl) · [Read the lookup example](lookup.py) · [Review the generator and six tests](https://github.com/dlab-anton/skydex/commit/b2d1ae0ee838483ed029960116927aaa4112e935)

### What to expect

| Search | Result in this snapshot |
| --- | --- |
| `TOI-4632 b` | [Row 4 of the TESS catalog](https://github.com/macrogrants/skydex/blob/99dd3e92699091bc404b97fff3402ae3cd5e81c6/findings/code/tess-prior-candidate-statistical-validations-2026/catalog.csv#L5), linked to the [parent finding](https://skydex.org/tess-prior-candidate-statistical-validations-2026) |
| `TIC 270355392` | TOI-4643 c and b at rows 8 and 20, plus the parent finding. A shared star can have several planets. |
| 60″ around (276.8622°, 45.4540°) | TOI-4632 b, 2.077″ from the search center |

### Try it in a minute

Download these two files to the same empty directory. The example uses Python 3’s standard library and makes no network requests during searches.

```sh
base=https://raw.githubusercontent.com/dlab-anton/skydex/catalog-preview/catalog
curl -fsSLO "$base/v1.jsonl"
curl -fsSLO "$base/lookup.py"
python3 lookup.py --id 'TOI-4632 b'
python3 lookup.py --id 'TIC 270355392'
python3 lookup.py --cone 276.8622 45.4540 60
```

The script verifies the file’s checksum and prints JSON with `manifest` and `matches`. Name and identifier searches ignore capitalization and extra spaces. Cone search takes ICRS right ascension and declination in degrees and a radius in arcseconds. It skips moving targets and rows without coordinates. Check the record type, withdrawal flag and source before interpreting a match.

### What's covered

The [source revision](https://github.com/macrogrants/skydex/tree/99dd3e92699091bc404b97fff3402ae3cd5e81c6) yields **1,342 findings** and **290 individual member rows** in about 815 KB. The snapshot covers 39 of 373 batches at member level. Another 217 have no listed `catalog.csv`, 107 have unsupported headers and 10 have a row count mismatch. All retain their finding records.

A miss is inconclusive. This export excludes open PRs, follow-ups, JSON attachments and names that only appear in prose. For example, `TOI-4632.01` appears in a credit field and would need a structured alias to match.

### How it works

1. Read top-level finding headers. For batches, consider only a declared `findings/code/<slug>/catalog.csv`. No submitted code runs.
2. Write a `finding` line for each publication. Add a `member` line for each supported CSV row, using the same slug and a one-based data row. Keep related TIC and Gaia IDs separate from aliases. An incomplete table contributes no member rows and the finding records the reason.
3. Put the source commit, license, coverage and SHA-256 of the remaining bytes in a `manifest` on the first line. A future publishing job could regenerate the same file alongside existing metadata.

For new tables use `object_name`, optional semicolon-separated `identifiers`, paired `ra_deg` and `dec_deg`, and optional `epoch_mjd`. Preserve any science columns. Existing tables with both coordinate headers and exactly one of `name`, `label` or `designation` also work. Row count must match `batch_count`.

### Rebuild from source

In a clean, full-history checkout of this branch with PyYAML installed, run the following from the repository root.

```sh
python3 scripts/test_generate_catalog.py
python3 scripts/generate_catalog.py
git diff --exit-code -- catalog/v1.jsonl
```

The generator and tests are isolated in [one commit](https://github.com/dlab-anton/skydex/commit/b2d1ae0ee838483ed029960116927aaa4112e935) for review or reuse. The snapshot and lookup example are separate. This branch adds no scheduled jobs, deployments, credentials or services.

Data derived from [Skydex contributors](https://github.com/macrogrants/skydex) under [CC BY 4.0](../LICENSE-CONTENT). Each finding includes its contributor credit. Code is covered by the [MIT license](../LICENSE-CODE).
