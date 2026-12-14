# Layout overrides for Spanish poster (A0)
# These values are merged into FAN_GROUPS from generate-a0.py.

# All 12 fan headings. left, center, or right.
# left: left edge of the text block, right: right edge, center: centered over it.
HEADING_ALIGN = "center"

# Cover-Reihe: eine Buchbreite nach links.
COVER_DX_W = -1.0

FAN_GROUPS_OVERRIDES = {
    # --- Left-side gesund fields: nudge like English ---
    # „El derecho asegura…“ unter „La economía compra…“, rechts am Fließtext.
    # Die Wirtschaft geht diese Runde um 1 hoch und zieht das Recht mit.
    # +0,2 danach ergibt netto 1,3 Texthöhen über der vorigen Lage.
    "dm-04g": {
        "x_nudge_frac": 0.10,
        "place_below": "dm-05k",
        "heading_align": "right",
        "heading_ink": True,
        "y_nudge_after_place_blocks": 0.2,
        "y_nudge_last_blocks": 2.5,  # „El derecho asegura…“ 2,5 Texthöhen nach unten
    },
    # „La economía sostiene…“ unter „El dinero…“, dann ⅓ Texthöhe tiefer und nach links.
    "dm-05g": {
        "x_nudge_frac": 5.0 / 12.0,
        "place_below": "dm-06k",
        "y_nudge_after_place_blocks": 1.0 / 3.0,
        "y_nudge_last_blocks": 2.2,  # „La economía sostiene…“ 2 Texthöhen nach unten
        "x_nudge_blocks": -1.0 / 3.0 - 0.5,
    },
    # „La economía hace posible la vida“: rechts am Fließtext, Höhe wie zuvor.
    "dm-06g": {
        "x_nudge_frac": 5.0 / 12.0,
        "heading_align": "right",
        "heading_ink": True,
        "y_nudge_final_blocks": -3.1,
        "y_nudge_last_blocks": 1.7,  # „La economía hace posible…“ 2 Texthöhen nach unten
        "x_nudge_blocks": -0.5,
    },
    # --- Right-side krank fields: nudge up slightly ---
    "dm-03k": {
        "y_nudge_blocks": -1.0,
        "y_nudge_settled_blocks": -2.0,
        "y_nudge_last_blocks": 0.6,  # „La política determina…“ 1 Texthöhe nach unten
    },
    "dm-01k": {
        "y_nudge_blocks": -1.0,
        "heading_align": "left",
        "y_nudge_final_blocks": -1.0,
        "y_nudge_settled_blocks": -2.0,
        "y_nudge_last_blocks": 1.0,  # „La ideología se convierte…“ 1 Texthöhe nach unten
    },
    "dm-02k": {
        "y_nudge_blocks": -1.0,
        "y_nudge_settled_blocks": -2.0,
        "y_nudge_last_blocks": 0.35,  # „El espíritu inventa…“ 1 Texthöhe nach unten
    },
    # --- Right-side gesund fields: move up so nothing is cut off ---
    # „El derecho protege la libertad…“: vier Texthöhen nach oben.
    "dm-03g": {
        "y_shift_block": -1,
        "y_nudge_blocks": -0.5,
        "y_nudge_final_blocks": -4.0,
        "y_nudge_last_blocks": 1.95,  # „El derecho protege…“ weitere 1 Texthöhe nach unten
    },
    # „El conocimiento configura…“: rechts am Fließtext, in den Halbkreis von dm-03g,
    # dann zwei Texthöhen nach unten.
    "dm-01g": {
        "y_shift_block": -1,
        "y_nudge_blocks": -0.5,
        "heading_align": "right",
        "heading_ink": True,
        "place_center_in": "dm-03g",
        "y_nudge_last_blocks": 7.9,  # „El conocimiento configura…“ weitere 1 Texthöhe nach unten
    },
    # Unterster rechter Fächer in die Hälfte von „El conocimiento configura…“, linksbündig.
    "dm-02g": {
        "y_shift_block": -1,
        "y_nudge_blocks": -1.0,
        "y_shift_heading_lh": 0.0,
        "y_nudge_after_blocks": 0.0,
        "place_heading_at": "dm-01g",
        "place_heading_frac": 0.5,
        "heading_align": "left",
        "y_nudge_last_blocks": 8.75,  # „Las capacidades fecundan…“ weitere 1 Texthöhe nach unten
    },
    # „La economía compra…“: rechts am Fließtext, eine Texthöhe über der vorigen Lage.
    "dm-05k": {
        "heading_align": "right",
        "heading_ink": True,
        "y_nudge_final_blocks": -2.26,
        "y_nudge_last_blocks": 1.5,  # „La economía compra…“ 1,5 Texthöhen nach unten
        "x_nudge_blocks": -0.5,
    },
    # „El dinero compra…“ unter „La política hace la guerra“.
    "dm-06k": {
        "place_below": "dm-04k",
        "x_nudge_blocks": -0.5,
        "y_nudge_last_blocks": 1.2,  # „El dinero compra…“ 1 Texthöhe nach unten
    },
    # „La política hace la guerra“: rechts am Fließtext, zwei Texthöhen über der oberen Politik-Überschrift.
    "dm-04k": {
        "heading_align": "right",
        "heading_ink": True,
        "align_heading_y_to": "dm-03k",
        "y_nudge_settled_blocks": -2.0,
        "y_nudge_last_blocks": 1.0,  # „La política hace la guerra…“ 1 Texthöhe nach unten
        "x_nudge_blocks": -0.5,
    },
}
