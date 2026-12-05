"""Text measurement and fitting for SVG output.

SVG has no text layout, so every string placed on the signal panel or the share card
is measured with the real advance widths of Schibsted Grotesk (the embedded font),
then wrapped, shrunk or ellipsized so it can never overflow its box.
"""

from __future__ import annotations

from statusd.fmt import clean

# Advance widths in 1/1000 em, extracted from the variable font at each weight.
_CHARS = " !\"#$%&'()*+,-./0123456789:;<=>?@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~“”‘’…·—–№é"
_WIDTHS: dict[int, tuple[int, ...]] = {
    400: (
        254, 240, 353, 654, 564, 850, 686, 199, 309, 309, 443, 635, 265, 488, 280, 444,
        611, 343, 572, 576, 584, 580, 595, 531, 579, 594, 280, 268, 635, 635, 635, 529,
        885, 700, 645, 703, 697, 585, 561, 718, 720, 354, 536, 660, 545, 868, 729, 770,
        615, 770, 633, 613, 644, 673, 678, 935, 652, 623, 595, 310, 444, 310, 635, 500,
        500, 551, 589, 551, 589, 573, 341, 555, 567, 242, 272, 552, 262, 873, 581, 597,
        590, 590, 401, 513, 340, 581, 554, 812, 559, 548, 504, 327, 239, 327, 635, 463,
        463, 265, 265, 726, 280, 1000, 500, 1176, 573,
    ),
    600: (
        227, 265, 382, 694, 586, 888, 691, 213, 333, 333, 420, 635, 282, 473, 295, 466,
        624, 381, 587, 592, 611, 602, 607, 554, 600, 608, 295, 285, 635, 635, 635, 551,
        907, 724, 666, 712, 721, 598, 575, 726, 740, 398, 568, 701, 566, 910, 752, 769,
        650, 769, 667, 635, 671, 700, 700, 980, 704, 645, 619, 342, 466, 342, 635, 500,
        500, 579, 613, 571, 613, 587, 358, 569, 589, 268, 291, 586, 284, 897, 603, 605,
        614, 613, 436, 532, 365, 603, 585, 854, 588, 585, 528, 347, 260, 347, 635, 506,
        506, 282, 282, 786, 295, 1000, 500, 1208, 587,
    ),
    700: (
        210, 281, 400, 719, 600, 911, 695, 221, 348, 348, 406, 635, 292, 463, 304, 479,
        632, 404, 597, 603, 627, 616, 616, 568, 612, 617, 304, 296, 635, 635, 635, 564,
        922, 738, 679, 717, 736, 605, 584, 730, 753, 426, 589, 726, 579, 936, 768, 768,
        672, 768, 689, 648, 689, 718, 714, 1008, 735, 659, 634, 362, 479, 362, 635, 500,
        500, 596, 628, 583, 627, 597, 370, 579, 604, 284, 303, 607, 298, 913, 617, 611,
        628, 628, 458, 544, 380, 617, 604, 880, 606, 609, 542, 360, 273, 359, 635, 533,
        533, 292, 292, 824, 304, 1000, 500, 1228, 597,
    ),
    800: (
        192, 297, 418, 746, 614, 936, 699, 230, 364, 364, 392, 635, 304, 454, 314, 494,
        640, 429, 606, 614, 645, 631, 624, 583, 626, 626, 314, 307, 635, 635, 635, 578,
        937, 754, 693, 723, 752, 614, 594, 735, 767, 456, 610, 753, 593, 962, 783, 767,
        695, 767, 712, 663, 707, 736, 729, 1038, 769, 673, 650, 383, 494, 383, 635, 500,
        500, 614, 644, 595, 643, 606, 381, 588, 618, 301, 315, 630, 312, 929, 632, 617,
        644, 644, 481, 557, 396, 632, 625, 908, 626, 634, 558, 373, 287, 373, 635, 561,
        561, 304, 304, 864, 314, 1000, 500, 1249, 606,
    ),
    900: (
        176, 312, 437, 771, 628, 959, 702, 238, 379, 379, 377, 635, 314, 444, 323, 507,
        648, 452, 616, 624, 662, 645, 632, 597, 639, 635, 323, 318, 635, 635, 635, 591,
        951, 769, 707, 728, 768, 622, 603, 740, 779, 483, 630, 778, 605, 988, 798, 767,
        717, 767, 733, 676, 725, 753, 742, 1066, 801, 687, 665, 403, 507, 402, 635, 500,
        500, 631, 658, 607, 658, 615, 393, 597, 632, 317, 327, 651, 326, 945, 646, 622,
        659, 658, 502, 569, 412, 646, 644, 934, 644, 657, 573, 385, 300, 385, 635, 588,
        588, 314, 314, 901, 323, 1000, 500, 1269, 615,
    ),
}
_INDEX = {c: i for i, c in enumerate(_CHARS)}
_FALLBACK = _INDEX["n"]  # unknown glyphs are measured like a lower-case n
ELLIPSIS = "…"


def _weight_key(weight: int) -> int:
    return min(_WIDTHS, key=lambda w: abs(w - weight))


def text_width(text: str, size: float, weight: int = 400, tracking: float = 0.0) -> float:
    """Width in px of ``text`` set at ``size`` px. ``tracking`` is letter-spacing in em."""
    table = _WIDTHS[_weight_key(weight)]
    units = sum(table[_INDEX.get(ch, _FALLBACK)] for ch in clean(text))
    return units * size / 1000 + tracking * size * len(text)


def ellipsize(
    text: str, max_width: float, size: float, weight: int = 400, tracking: float = 0.0, force: bool = False
) -> str:
    """Return ``text`` if it fits, else the longest prefix that fits plus an ellipsis.

    With ``force`` the ellipsis is always added (used when later text was dropped).
    """
    text = " ".join(clean(text).split())
    if not force and text_width(text, size, weight, tracking) <= max_width:
        return text
    lo, hi = 0, len(text)
    while lo < hi:  # binary search the longest prefix that still fits with the ellipsis
        mid = (lo + hi + 1) // 2
        if text_width(text[:mid].rstrip() + ELLIPSIS, size, weight, tracking) <= max_width:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip(" ,;:-\u2013\u2014") + ELLIPSIS


def _wrap(
    text: str, max_width: float, size: float, weight: int, max_lines: int, tracking: float
) -> tuple[list[str], bool]:
    queue = clean(text).split()
    if not queue:
        return [""], False
    lines: list[str] = []
    cur = ""
    while queue:
        trial = f"{cur} {queue[0]}" if cur else queue[0]
        if text_width(trial, size, weight, tracking) <= max_width:
            cur = trial
            queue.pop(0)
            continue
        if cur:
            lines.append(cur)
            cur = ""
        else:  # a single word wider than the box: hard-break it
            word = queue[0]
            cut = len(word) - 1
            while cut > 1 and text_width(word[:cut], size, weight, tracking) > max_width:
                cut -= 1
            lines.append(word[:cut])
            queue[0] = word[cut:]
        if len(lines) == max_lines:
            break
    if cur:
        lines.append(cur)
    overflow = bool(queue)
    if overflow:
        lines[-1] = ellipsize(lines[-1], max_width, size, weight, tracking, force=True)
    return lines, overflow


def wrap_width(
    text: str, max_width: float, size: float, weight: int = 400, max_lines: int = 2, tracking: float = 0.0
) -> list[str]:
    """Greedy word-wrap to ``max_width`` px; the last allowed line ends in an ellipsis if text remains."""
    return _wrap(text, max_width, size, weight, max_lines, tracking)[0]


def fit_text(
    text: str,
    max_width: float,
    size: float,
    min_size: float,
    weight: int = 400,
    max_lines: int = 1,
    tracking: float = 0.0,
    step: float = 2,
) -> tuple[float, list[str]]:
    """Largest size in [min_size, size] at which ``text`` fits in ``max_lines``; ellipsized at min_size."""
    s = size
    while s > min_size:
        lines, overflow = _wrap(text, max_width, s, weight, max_lines, tracking)
        if not overflow:
            return s, lines
        s -= step
    return min_size, _wrap(text, max_width, min_size, weight, max_lines, tracking)[0]
