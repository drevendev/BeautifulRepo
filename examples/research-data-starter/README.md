# Fictional site counts: a reproducible data-repository example

This is a **fully fabricated** dataset for demonstrating a transparent
analysis path, not scientific observations or an operational dataset.
It contains no people, coordinates, access credentials or real measurements.

## Dataset and provenance

- `data/observations.csv`: six invented rows across two fictional sites,
  A and B, on three arbitrarily chosen dates. This file was authored directly
  for the BeautifulRepo documentation example; it was not obtained from an
  external data provider.
- CSV columns: `date` (valid calendar date in ASCII `YYYY-MM-DD` form),
  `site` (fictional identifier matching `[A-Z][A-Z0-9_-]*`), and `count`
  (nonnegative integer written with ASCII digits `0–9`). The column order is
  exactly `date,site,count`; missing values and surrounding whitespace are rejected.
- Primary key: (`date`, `site`) must be unique.
- Units: invented event counts; there is no sampling frame or real-world claim.
- Source terms: files are provided as part of BeautifulRepo's MIT-licensed
  example. The fixture does not imply that external datasets share this license.
- **Fixture integrity:** SHA-256 of the exact checked-in `data/observations.csv` bytes is
  `126286146ce550b525a0a7d995507a8c8c9db8155471fed79a1f4243483089e8`.
  The test suite verifies this digest to flag accidental changes to the teaching fixture.
  This is evidence for *these bytes only*, not a provenance record for real research.

## Reproduce the result

**Verified:** Python 3.13.5 on 2026-10-16 in the local example directory;
other environments have not been independently checked. Standard library only.

From `examples/research-data-starter`:

```bash
python analysis.py
python -m unittest discover -s tests -v
```

The analysis uses the checked-in CSV by default and emits JSON equivalent to
[`expected-result.json`](expected-result.json), the shared expected-output fixture
used by the nested example tests and the root integration checks. The JSON
shown here and in the handbook guide is checked against that same fixture, so
an edited documentation total cannot silently diverge from the tested result.

<!-- beautifulrepo:research-result:start -->
```json
{
  "grand_total": 60,
  "rows": 6,
  "totals": {
    "A": 36,
    "B": 24
  }
}
```
<!-- beautifulrepo:research-result:end -->

Use `python analysis.py --input PATH` to inspect another *local* CSV with the
same schema. The tool does not fetch external data or modify input files.
Validation rejects duplicate (date, site) records, invalid calendar dates,
negative/noninteger counts, missing fields and unexpected columns. Valid quoted
CSV fields are accepted; unterminated quoted fields and characters after a
closing quote before the next delimiter or record boundary are rejected.
Python's integer-to-decimal conversion limit can also reject very large counts
or their aggregate. If that happens, the command exits 1 with the same generic
`Data validation failed: ValueError` diagnostic and no partial JSON. The tool
does not change the interpreter's limit.

The example accepts at most **1 MiB (1,048,576 bytes)** of CSV input, including
an optional UTF-8 BOM and line endings. Larger input exits 1 with
`Data validation failed: ValueError` on stderr and no stdout. The cap is checked
before decoding or aggregating; it is a teaching-tool budget, not a general
research dataset limit. Blank lines are ignored by the CSV reader but count
toward the byte budget. This is not a sandbox against hostile special files
or concurrent modifications.

The result is a toy sum, not research replication, scientific validation,
privacy certification or evidence that any external data was collected. The
sample does not have a DOI, public archive deposit or paper citation.

## Try a known failure

From the same directory, use the deliberately invalid
[duplicate-key.csv](data/duplicate-key.csv). Its last row repeats the first
row's `(date, site)` key, with a different count. No external data or writes
are needed.

```bash
python analysis.py --input data/duplicate-key.csv
```

Expected stderr:

```text
Data validation failed: ValueError
```

Expected exit code: **1**; stdout is empty. The program refuses to emit a
partial aggregate and does not echo the offending record. The example's
nested test suite checks the command, both streams, exit code and unchanged
fixture bytes against this documented route. The generic error class alone
does not identify which input rule failed; this fixture has a known defect.

## Try a documented correction

For this invented example only, assume the fictional source confirms that the
last record belongs to `2026-01-02`, not `2026-01-01`. The checked-in
[corrected-key.csv](data/corrected-key.csv) changes that date alone and preserves
all three counts. Keep the invalid fixture as evidence; do not overwrite it.
For real data, resolve conflicting records against an authorized source and
record the decision before changing a copy. Do not silently drop duplicates or
invent a replacement date just to make validation pass.

```bash
python analysis.py --input data/corrected-key.csv
```

Expected JSON (exit code **0**, empty stderr):

```json
{
  "grand_total": 34,
  "rows": 3,
  "totals": {
    "A": 27,
    "B": 7
  }
}
```

This positive control proves that the documented single-field correction is
sufficient for this synthetic fixture. It does not validate the truth of a
real observation or justify a general duplicate-resolution policy.

Read the [research-data repository guide](../../guides/research-data-repositories.md)
for the wider checklist. The source files here inherit the repository's
[MIT license](../../LICENSE).
