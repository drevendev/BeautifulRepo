#!/usr/bin/env python3
"""Read-only, offline commit inventory for an evidence-led release-note draft."""

import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys


class InventoryError(ValueError):
    """The requested history cannot be inventoried reliably."""


def ordinary_checkout_directory(path: Path) -> Path:
    """Reject redirected lexical components before reading a selected checkout.

    An alias to another local repository can silently expose that repository's
    commit subjects. This point-in-time check is not a filesystem sandbox and
    does not attest Git's own repository configuration.
    """
    selected = path if path.is_absolute() else Path.cwd() / path
    for component in reversed((selected, *selected.parents)):
        try:
            info = component.lstat()
        except OSError as exc:
            raise InventoryError("checkout path cannot be inspected") from exc
        if (stat.S_ISLNK(info.st_mode)
                or bool(getattr(info, "st_reparse_tag", 0))
                or bool(getattr(info, "st_file_attributes", 0)
                        & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0))
                or getattr(component, "is_junction", lambda: False)()):
            raise InventoryError("checkout path contains a symlink or reparse point")
        if not stat.S_ISDIR(info.st_mode):
            raise InventoryError("checkout path must contain only directories")
    return selected


def git(target: Path, *args: str, allow_missing: bool = False) -> str | None:
    # Git -C does not override inherited GIT_DIR/GIT_WORK_TREE. Without isolation,
    # an inventory for one checkout can silently report another checkout's SHAs.
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("GIT_")}
    # Do not let a partial clone lazily fetch missing objects. Deny Git
    # transports as a fallback for older Git versions that ignore the flag.
    # Status inspection must not refresh the index or take optional locks.
    env.update({"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1",
                "GIT_ALLOW_PROTOCOL": ""})
    try:
        result = subprocess.run(
            # A local replace ref can return altered contents under the original SHA.
            ["git", "--no-replace-objects", "-C", str(target), "--no-pager", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=20, check=False, env=env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InventoryError(f"could not read local Git history: {exc}") from exc
    if result.returncode != 0:
        if allow_missing:
            return None
        raise InventoryError(f"git {args[0]} failed: {result.stderr.strip()[:300]}")
    return result.stdout.strip()


def inventory(target: Path, base: str | None = None, limit: int = 200,
              *, include_root: bool = False) -> dict:
    if limit < 1 or limit > 500:
        raise InventoryError("--limit must be between 1 and 500")
    target = ordinary_checkout_directory(target)
    root = git(target, "rev-parse", "--show-toplevel")
    if not root:
        raise InventoryError("target must be inside a local Git checkout")
    target = ordinary_checkout_directory(Path(root))
    # Legacy grafts rewrite parent relationships even with --no-replace-objects.
    # Ask Git for the common metadata path (also works in linked worktrees).
    grafts = git(target, "rev-parse", "--git-path", "info/grafts")
    if not grafts:
        raise InventoryError("could not locate Git graft file")
    try:
        (target / Path(grafts)).lstat()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise InventoryError("could not inspect Git graft file") from exc
    else:
        raise InventoryError("local Git graft file exists; use a checkout without grafts")
    # Git treats the boundary of a shallow clone as a root, which would
    # otherwise silently produce an incomplete (often empty) inventory.
    # Reject even explicit-base requests: this is a complete-history tool.
    if git(target, "rev-parse", "--is-shallow-repository") != "false":
        raise InventoryError("shallow or unverified Git history; fetch complete history first")
    head = git(target, "rev-parse", "--verify", "HEAD^{commit}")
    assert head is not None
    # Full object names are 40 hex digits in SHA-1 repositories and 64 in
    # SHA-256 repositories. Use the resolved HEAD's width for this checkout.
    if len(head) not in (40, 64) or not re.fullmatch(r"[0-9a-f]+", head):
        raise InventoryError("unsupported Git commit object format")
    hash_width = len(head)
    tag = None
    if base is not None:
        if not re.fullmatch(rf"[0-9a-fA-F]{{7,{hash_width}}}", base):
            raise InventoryError("--base must be a hexadecimal commit SHA")
        # A hexadecimal ref name can shadow an abbreviated object name.
        # Resolve the object prefix, not Git's revision-name precedence.
        matches = (git(target, "rev-parse", f"--disambiguate={base}") or "").splitlines()
        if len(matches) != 1 or git(target, "cat-file", "-t", matches[0]) != "commit":
            raise InventoryError("--base must identify a unique local commit object")
        base_sha = matches[0]
        base_kind = "explicit"
    else:
        tag = git(target, "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*", "HEAD", allow_missing=True)
        if tag:
            # describe selects a tag, but a short ref name can resolve elsewhere.
            base_sha = git(target, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
            base_kind = "tag"
        else:
            roots = (git(target, "rev-list", "--max-parents=0", "HEAD") or "").splitlines()
            if len(roots) != 1:
                raise InventoryError("history has no unique root; pass --base with a commit SHA")
            base_sha = roots[0]
            base_kind = "root"
    assert base_sha is not None
    if not re.fullmatch(rf"[0-9a-f]{{{hash_width}}}", base_sha):
        raise InventoryError("base commit object format does not match HEAD")
    if git(target, "merge-base", "--is-ancestor", base_sha, head, allow_missing=True) is None:
        raise InventoryError("base is not an ancestor of HEAD")
    if include_root and base_kind != "root":
        raise InventoryError("--include-root requires automatic root selection without a reachable version tag or --base")
    # The initial commit can itself contain user-visible features. For a first
    # release, traverse the complete history only when explicitly requested.
    history = head if include_root else f"{base_sha}..{head}"
    count = int(git(target, "rev-list", "--count", history) or "0")
    if count > limit:
        raise InventoryError(f"{count} commits exceed --limit {limit}; choose a narrower --base")
    # NUL is Git's record terminator with -z. Unlike str.splitlines(),
    # it does not interpret Unicode line separators inside commit subjects
    # as new records, and an empty subject is a valid field.
    raw = git(target, "log", "-z", "--no-show-signature", "--encoding=UTF-8",
              "--format=%H%x00%s", history) or ""
    fields = raw.split("\0") if raw else []
    if fields and (fields.pop() != "" or len(fields) % 2):
        raise InventoryError("could not parse a commit record")
    commits = []
    for sha, subject in zip(fields[::2], fields[1::2], strict=True):
        if not re.fullmatch(rf"[0-9a-f]{{{hash_width}}}", sha):
            raise InventoryError("could not parse a commit record")
        commits.append({"sha": sha, "subject": subject})
    if len(commits) != count:
        raise InventoryError("commit inventory does not match the selected history count")
    # Commit history is not the current worktree. Report only a boolean: local
    # paths can be sensitive, and no uncommitted content belongs in this report.
    # Disable a configured fsmonitor hook and unnecessary rename similarity
    # detection (which may need missing blobs in a partial clone).
    dirty = bool(git(target, "-c", "core.fsmonitor=false", "status",
                     "--porcelain=v1", "--untracked-files=normal", "--no-renames"))
    return {
        "status": "unreleased_draft_only", "head_commit": head, "base_commit": base_sha,
        "base_kind": base_kind, "base_tag": tag, "commit_count": count,
        "worktree_dirty": dirty, "commits": commits,
        **({"includes_root": True} if include_root else {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="local Git repository path")
    parser.add_argument("--base", help="explicit ancestor commit SHA, otherwise nearest reachable v* tag or unique root")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--include-root", action="store_true",
                        help="include the initial commit for an automatic no-tag first-release draft")
    args = parser.parse_args()
    try:
        data = inventory(args.target, args.base, args.limit, include_root=args.include_root)
    except InventoryError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    # ASCII escapes keep the JSON stream usable on legacy console encodings
    # while JSON decoding recovers the same Unicode subject text.
    print(json.dumps(data, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
