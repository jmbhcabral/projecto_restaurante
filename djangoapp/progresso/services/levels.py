# djangoapp/progresso/services/levels.py
from __future__ import annotations

# XP total thresholds for each level (inclusive).
# Tune these values after observing real usage for 2-4 weeks.
LEVEL_XP_TOTAL = [
    (0, 0),
    (1, 100),
    (2, 250),
    (3, 450),
    (4, 700),
    (5, 1000),
    (6, 1400),
    (7, 1900),
    (8, 2500),
    (9, 3200),
    (10, 4000),
]

LEVEL_BADGES = {
    0: "lvl_0_new",
    1: "lvl_1_starter",
    2: "lvl_2_regular",
    3: "lvl_3_engaged",
    4: "lvl_4_fan",
    5: "lvl_5_pro",
    6: "lvl_6_veteran",
    7: "lvl_7_elite",
    8: "lvl_8_legend",
    9: "lvl_9_mythic",
    10: "lvl_10_icon",
}

# Small monetary bonus on level-up (milli-units: 1000 = 1.000 points/€).
LEVEL_UP_REWARDS_MILLI = {
    1: 200,
    3: 300,
    5: 500,
    8: 700,
    10: 1000,
}


def compute_level(xp_total: int) -> int:
    lvl = 0
    for level, min_xp in LEVEL_XP_TOTAL:
        if xp_total >= min_xp:
            lvl = level
    return lvl


def badge_for_level(level: int) -> str:
    return LEVEL_BADGES.get(level, "")


def _threshold_for_level(level: int) -> int:
    for lvl, min_xp in LEVEL_XP_TOTAL:
        if lvl == level:
            return int(min_xp)
    return 0


def _next_level_and_threshold(level: int) -> tuple[int, int] | None:
    """
    Returns (next_level, next_level_xp_total) or None if already max level.
    """
    for i, (lvl, min_xp) in enumerate(LEVEL_XP_TOTAL):
        if lvl == level:
            if i + 1 >= len(LEVEL_XP_TOTAL):
                return None
            nxt_lvl, nxt_min_xp = LEVEL_XP_TOTAL[i + 1]
            return int(nxt_lvl), int(nxt_min_xp)
    return None


def level_progress_to_next(xp_total: int) -> dict[str, int]:
    """
    Compute progress to next level based on LEVEL_XP_TOTAL.

    Returns:
      - level
      - next_level
      - next_level_xp_total
      - xp_to_next
      - level_progress_percent (0..100)
    """
    xp_total = int(xp_total or 0)
    xp_total = max(0, xp_total)

    level = compute_level(xp_total)

    nxt = _next_level_and_threshold(level)
    if not nxt:
        # max level
        last_threshold = int(LEVEL_XP_TOTAL[-1][1]) if LEVEL_XP_TOTAL else 0
        return {
            "level": int(level),
            "next_level": int(level),
            "next_level_xp_total": int(last_threshold),
            "xp_to_next": 0,
            "level_progress_percent": 100,
        }

    next_level, next_threshold = nxt
    current_threshold = _threshold_for_level(level)

    span = max(1, next_threshold - current_threshold)
    progressed = xp_total - current_threshold
    progressed = max(0, min(span, progressed))

    percent = int(round((progressed / span) * 100))
    percent = max(0, min(100, percent))

    return {
        "level": int(level),
        "next_level": int(next_level),
        "next_level_xp_total": int(next_threshold),
        "xp_to_next": max(0, int(next_threshold - xp_total)),
        "level_progress_percent": int(percent),
    }