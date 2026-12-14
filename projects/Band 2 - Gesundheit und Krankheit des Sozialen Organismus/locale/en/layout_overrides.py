# Layout overrides for English poster (A0)
# These values are merged into FAN_GROUPS from generate-a0.py.

# All 12 fan headings. left, center, or right.
# left: left edge of the text block, right: right edge, center: centered over it.
HEADING_ALIGN = "center"

# Match German A0 geometry: lower health triangle into the gap, Steiner quote left.
GESUND_PANEL_DX = 220.0
INNER_GESUND_DX = {
    "Gleichheit": 0.0,
    "Freiheit": 0.0,
    "Brüderlichkeit": -45.0,
}
HAUPTSATZ_X_LEFT_LETTERS = 6
# Cover-Reihe: eine Buchbreite nach links (Default bleibt COVER_DX_H).
COVER_DX_W = -1.0

FAN_GROUPS_OVERRIDES = {
    # --- Left-side gesund fields: ¼ text width to the left ---
    "dm-04g": {
        "x_nudge_frac": 0.10,       # was 0.35 — minus 0.25
    },
    "dm-05g": {
        "x_nudge_frac": 5.0 / 12.0, # was 2/3 — minus 0.25
    },
    "dm-06g": {
        "x_nudge_frac": 5.0 / 12.0, # was 2/3 — minus 0.25
    },
    # --- Right-side krank fields: nudge up slightly ---
    "dm-03k": {
        "y_nudge_blocks": -1.0,      # 1 text height up
    },
    "dm-01k": {
        "y_nudge_blocks": -1.0,      # 1 text height up
    },
    "dm-02k": {
        "y_nudge_blocks": -1.0,      # 1 text height up
    },
    # --- Right-side gesund fields: move up so nothing is cut off ---
    "dm-03g": {
        "y_shift_block": -1,         # was 1 — move up by 2 block heights
        "y_nudge_blocks": -0.5,      # extra half text height up
    },
    "dm-01g": {
        "y_shift_block": -1,         # was 0 — move up by 1 block height
        "y_nudge_blocks": -0.5,      # extra half text height up
    },
    "dm-02g": {
        "y_shift_heading_lh": 0.0,   # was 1.0 — remove heading gap
        "y_nudge_after_blocks": 0.0, # was 1/3 — remove extra nudge
    },
}
