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