# Keep repository images proportionate to their evidence

A useful screenshot can still make a checkout heavier than necessary. Before adding
hero images, animated demos or multiple theme variants, inventory the **image files
actually present in the selected checkout**. Decide what is worth retaining, and keep
important results available as text even when an image does not load.

GitHub [recommends keeping repositories small](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
for cloning and maintenance. Its Git file-size restrictions are **not** image
performance budgets. GitHub also [recommends repository-relative image links](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax)
for Markdown. Both official pages were checked **2026-11-22 UTC**.

## Reproduce an offline inventory

From a Python 3.11+ BeautifulRepo checkout:

```sh
python -I tools/media_budget.py --root .
python -I tools/media_budget.py --root ../my-repo --max-file-kib 512 --max-total-kib 4096 --format json
```

The original, dependency-free inventory uses file metadata only. It looks for
.png, .jpg, .jpeg, .gif, .webp, .svg, .avif and .apng, without
opening or decoding images, following directory/symbolic-link redirects
or calling the network. The selected root **and every lexical parent** must
be ordinary directories: a path such as `/tmp/link-to-elsewhere/repo` is
refused even if its final `repo` directory is not itself a symlink. On
Windows, detected reparse points (including junctions) are refused in both
root components and inventoried entries, even if the reported tag is unknown
or only the reparse-point attribute is available. See the [Python stat result
documentation](https://docs.python.org/3/library/os.html#os.stat_result).
The root preflight checks ancestors before descendants. Use the physical
checkout path rather than an alias. This is a metadata preflight, not a
sandbox against concurrent filesystem changes or a guarantee of detecting
all filesystem-specific redirections.
It also refuses image files with multiple hard links
(`st_nlink != 1`, including an unavailable count): an alias could point
outside the selected checkout and metadata cannot establish where every link
lives. On Windows, `os.DirEntry.stat()` does not supply a meaningful link count;
the tool uses an uncached `os.stat(..., follow_symlinks=False)` instead. See the
[Python `os.scandir` documentation](https://docs.python.org/3/library/os.html#os.DirEntry.stat). Such a file makes the
inventory **incomplete** (exit 2) and is excluded from totals; this is
conservative, even when all the links happen to be inside the checkout.
Non-image hard links are outside this inventory's scope. The tool skips
.git, node_modules and common local virtual environments **by entry name,
before checking redirects**: a symlinked or dangling `node_modules` or `.venv`
does not make the report incomplete, because that tree is excluded entirely.
A symlink outside those excluded names still produces incomplete evidence.
Other nested folders count. The largest five images are listed by default so a
maintainer can choose what to investigate first. Use `--largest N` to change the
ranking length (0–10000, bounded by the scan's entry limit). For example:

```sh
python -I tools/media_budget.py --root . --largest 20 --group-by-directory
python -I tools/media_budget.py --root . --largest 0 --format json
```

Zero suppresses the text ranking and leaves an empty JSON `largest` array.
A larger value can list every counted image, ordered by descending bytes and
then path. The limit affects only the ranking, not the scan, findings, totals,
directory breakdown or exit status. Incomplete inventories remain incomplete.
The default advisory budgets (1 MiB per
file, 8 MiB total) are **our example values**, not GitHub requirements,
image-accessibility standards or measured page-load thresholds.

Exit **0** means the chosen size budgets were met for the inventoried files;
**1** means at least one configured budget was exceeded; **2** means input or inventory
was incomplete (including a redirect or scan limit). status in JSON
separates ok, findings and incomplete. The total includes unreferenced
assets and both light/dark variants; it is **not** what the README loads in a
browser. The checker neither parses Markdown references nor measures
compression, bandwidth, Git history, render quality or layout shifts.

## Find the directories that carry the most image weight

For a larger checkout, request a directory breakdown without another scan:

```sh
python -I tools/media_budget.py --root . --group-by-directory --format json
```

The optional `by_directory` array groups inventoried files by their first path
component (root-level files use `.`). Each row has `directory`, `files` and
`bytes`; rows are sorted by descending bytes, then directory name. Text
output lists the same groups. For example, two nested assets totaling 50 bytes
and a 10-byte root image produce groups of 50 and 10 bytes respectively.
This helps prioritize which asset directory to inspect, even when no individual
file exceeds the budget. The flag changes neither thresholds nor exit codes;
groups in an incomplete report describe only the files actually counted.
Without the flag or a directory budget, the existing output is unchanged.

To enforce an agreed size limit for every top-level group, use the optional
`--max-directory-kib` budget. It automatically includes the directory breakdown:

```sh
python -I tools/media_budget.py --root . --max-directory-kib 2048 --format json
```

This applies the same threshold to each top-level directory (including nested
images) and to the combined root-level images (`.`). For example, two 600 KiB
images in `assets/` exceed a 1024 KiB directory budget even if each meets the
per-file budget. A group exactly at the limit passes. JSON adds
`max_directory_bytes` and one `directory_budget` finding per over-budget group;
file and total budgets still apply independently. Incomplete inventories retain
exit 2 and show only observed groups and findings. The directory limit is off by
default; choose it locally, not as a platform requirement.

## Identify filename extensions contributing the most bytes

Use an optional breakdown to prioritize image-format review, for example when
large GIF files account for most of a demo directory's size:

```sh
python -I tools/media_budget.py --root . --group-by-extension --group-by-directory --format json
```

The `by_extension` array contains `extension`, `files` and `bytes` for each
observed lowercase filename extension, sorted by descending bytes then
extension. Uppercase and lowercase suffixes are combined; `.jpg` and
`.jpeg` remain separate filename suffixes. The grouping does not detect
actual encoding or recommend conversion automatically. It shares the same
inventory, exclusion rules and partial-result boundaries as the directory
breakdown; grouping alone leaves budgets and exit codes unchanged.

To enforce one locally chosen cap per observed filename extension, use:

```sh
python -I tools/media_budget.py --root . --max-extension-kib 2048 --format json
```

This automatically includes `by_extension` and `max_extension_bytes` in JSON.
For example, two 600 KiB PNG files in different directories exceed a 1024 KiB
extension budget even when each meets the file and directory limits. A group
exactly at its threshold passes. Each over-budget group produces one
`extension_budget` finding whose `path` is the lowercase suffix, not a file.
`.jpg` and `.jpeg` remain separate groups. File, directory and total budgets
continue to apply independently. Partial inventories retain exit 2; the
reported findings and groups describe only counted files. The extension
budget is off by default and is not an encoding or web-performance check.
Without grouping or any extension budget, the existing report is unchanged.

To give an animated-demo suffix a stricter cap while allowing more PNG
screenshots, choose explicit overrides (illustrative project policy):

```sh
python -I tools/media_budget.py --root . --max-extension-kib 2048 --extension-limit .gif=512 --extension-limit .png=4096 --format json
```

Repeat `--extension-limit .EXT=KIB` for distinct supported suffixes. The
specific threshold replaces the common extension threshold only for that
suffix; without the common threshold, unlisted suffixes are unconstrained
by extension budgets. Per-file, directory and total budgets still apply.
Use a leading dot, a positive integer KiB amount and a supported suffix;
case-insensitive duplicates are refused rather than silently overwritten.
An absent suffix contributes no group or finding. JSON includes
`extension_limits_bytes`, mapping explicitly configured lowercase suffixes to
their byte thresholds, even for an incomplete scan. Text lists explicit limits.
These are filename policies, not evidence that a file is encoded as that format.

## Check that the checkout represents what you intend to measure

The tool scans the filesystem, not the Git index. Untracked and Git-ignored
images outside the named exclusions can count; tracked images absent from a
sparse checkout cannot count. A Git LFS pointer with an image extension is
counted at its local pointer-file size, not the size of the referenced object.

For a trusted Git checkout, inspect coverage separately before reporting the
result as a whole-project inventory:

- Run `git sparse-checkout list` in the target checkout to see active sparse
  patterns (a non-sparse checkout may report that it is not sparse).
- Run `git ls-files --others --exclude-standard` to see non-ignored untracked
  paths; ignored images can still count. Inspect relevant ignored paths too
  with `git ls-files --others --ignored --exclude-standard`.
- If Git LFS is used and its client is already installed, run
  `git lfs ls-files --size`. Its status marker distinguishes a full local
  object (`*`) from a pointer (`-`). A missing client or command failure
  is not evidence that no pointers exist.

For example, a fictional 132-byte pointer named `poster.png` declaring a
5 MiB object contributes only 132 bytes to this metadata report; a tracked
2 MiB screenshot outside a sparse working tree contributes zero. The
declared object size is not verified by this tool. Record the checkout
coverage alongside the result, or rerun against an authorized, fully
materialized checkout if whole-project coverage is needed. The inventory
never fetches LFS objects or changes sparse settings; the read-only commands
above are manual checks, not new prerequisites or automated merge gates.

See [GitHub's Git LFS explanation](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage),
[Git sparse-checkout](https://git-scm.com/docs/git-sparse-checkout) and
[Git LFS ls-files](https://github.com/git-lfs/git-lfs/blob/main/docs/man/git-lfs-ls-files.adoc)
(checked 2026-12-05 UTC).

## Use the findings, not just the numbers

Imagine a fictional README with a 3 MiB hero screenshot and two 1 MiB
light/dark variants. Start by checking whether each image proves a distinct
claim. Crop or re-export a redundant image **without sacrificing legibility**;
use a concise caption and a real text equivalent for essential details.
Compare the replacement visually at the widths and themes readers use. Run
python tools/docs_links.py and python tools/html_navigation.py to check
local destinations after renaming files, then manually verify actual rendering.

Set a budget appropriate to your project and document why. An intentionally
large research figure can deserve an exception; smaller bytes do not imply
better alt text or comprehension. Treat the inventory as **advisory** until
your own repository agrees on thresholds. Do not treat its PASS as a WCAG,
GitHub-rendering or web-performance certification.
