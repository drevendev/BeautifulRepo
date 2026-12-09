#!/usr/bin/env python3
"""Report WCAG 2.2 text-contrast ratios for opaque sRGB hex colors.

This is a color-pair calculator, not a rendered-page accessibility audit.
"""

from __future__ import annotations

import argparse
import json
import re

HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
THRESHOLDS = {("normal", "AA"): 4.5, ("large", "AA"): 3.0,
              ("normal", "AAA"): 7.0, ("large", "AAA"): 4.5}


def parse_color(value: str) -> tuple[int, int, int]:
    """Accept only fully specified opaque #RRGGBB colors."""
    if not HEX_COLOR.fullmatch(value):
        raise ValueError("expected an opaque six-digit #RRGGBB color")
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def luminance(color: tuple[int, int, int]) -> float:
    def linear(channel: int) -> float:
        s = channel / 255.0
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(channel) for channel in color)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def ratio(foreground: str, background: str) -> float:
    first = luminance(parse_color(foreground))
    second = luminance(parse_color(background))
    light, dark = max(first, second), min(first, second)
    return (light + 0.05) / (dark + 0.05)


def display_ratio(computed: float, thresholds) -> str:
    """Avoid displaying an unequal value as exactly a shown threshold."""
    displayed = f"{computed:.4f}"
    if any(float(displayed) == minimum and computed != minimum for minimum in thresholds):
        return repr(computed)
    return displayed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("foreground", help="opaque #RRGGBB text color")
    parser.add_argument("background", help="opaque #RRGGBB background color")
    additional = parser.add_mutually_exclusive_group()
    additional.add_argument("--also-background", action="append", default=[],
                            help="additional opaque #RRGGBB background color (repeatable)")
    additional.add_argument("--also-pair", nargs=2, action="append", default=[],
                            metavar=("FOREGROUND", "BACKGROUND"),
                            help="additional explicit opaque #RRGGBB pair (repeatable)")
    parser.add_argument("--text", choices=("normal", "large"), default="normal")
    parser.add_argument("--level", choices=("AA", "AAA"), default="AA")
    parser.add_argument("--all-thresholds", action="store_true",
                        help="show all four numeric text thresholds; keep the selected exit policy")
    parser.add_argument("--format", choices=("text", "json", "markdown"), default="text")
    args = parser.parse_args(argv)
    colors = [(args.foreground, args.background)]
    colors.extend((args.foreground, background) for background in args.also_background)
    colors.extend(args.also_pair)
    required = THRESHOLDS[(args.text, args.level)]
    pairs = []
    try:
        for foreground, background in colors:
            computed = ratio(foreground, background)
            pair = {"background": background, "ratio": computed,
                    "passes": computed >= required}
            if args.also_pair or args.all_thresholds:
                pair["foreground"] = foreground
            if args.all_thresholds:
                pair["thresholds"] = [
                    {"text": text, "level": level, "threshold": minimum,
                     "passes": computed >= minimum}
                    for (text, level), minimum in THRESHOLDS.items()
                ]
            pairs.append(pair)
    except ValueError as error:
        parser.error(str(error))
    passed = all(pair["passes"] for pair in pairs)
    if args.format == "json":
        report = {"threshold": required, "text": args.text,
                  "level": args.level, "passes": passed}
        if args.all_thresholds:
            report["pairs"] = pairs
        elif len(pairs) == 1:
            report["ratio"] = pairs[0]["ratio"]
        elif args.also_pair:
            report["pairs"] = pairs
        else:
            report.update(foreground=args.foreground, pairs=pairs)
        print(json.dumps(report, sort_keys=True))
    elif args.format == "markdown":
        print(f"Declared text-color pairs; WCAG 2.2 {args.level} {args.text} text "
              f"(minimum {required:g}:1). Overall: {'PASS' if passed else 'FAIL'}.")
        print()
        print("| Foreground | Background | Ratio | Selected result |"
              + (" AA normal | AA large | AAA normal | AAA large |" if args.all_thresholds else ""))
        print("| --- | --- | ---: | --- |"
              + (" --- | --- | --- | --- |" if args.all_thresholds else ""))
        shown_thresholds = THRESHOLDS.values() if args.all_thresholds else (required,)
        for pair in pairs:
            foreground = pair.get("foreground", args.foreground)
            displayed = display_ratio(pair["ratio"], shown_thresholds)
            outcome = "PASS" if pair["passes"] else "FAIL"
            row = f"| `{foreground}` | `{pair['background']}` | {displayed}:1 | {outcome} |"
            if args.all_thresholds:
                row += " " + " | ".join(
                    "PASS" if check["passes"] else "FAIL" for check in pair["thresholds"]
                ) + " |"
            print(row)
        print()
        print("Numeric checks of declared opaque colors only; not rendered accessibility conformance.")
    else:
        for pair in pairs:
            computed = pair["ratio"]
            status = "PASS" if pair["passes"] else "FAIL"
            shown_thresholds = THRESHOLDS.values() if args.all_thresholds else (required,)
            displayed = display_ratio(computed, shown_thresholds)
            if args.also_pair or args.all_thresholds:
                prefix = f"{pair['foreground']} on {pair['background']}: "
            else:
                prefix = f"On {pair['background']}: " if len(pairs) > 1 else ""
            print(f"{prefix}Contrast {displayed}:1; WCAG 2.2 {args.level} {args.text} text "
                  f"(minimum {required:g}:1): {status}")
            if args.all_thresholds:
                for check in pair["thresholds"]:
                    outcome = "PASS" if check["passes"] else "FAIL"
                    print(f"  {check['level']} {check['text']} "
                          f"(minimum {check['threshold']:g}:1): {outcome}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
