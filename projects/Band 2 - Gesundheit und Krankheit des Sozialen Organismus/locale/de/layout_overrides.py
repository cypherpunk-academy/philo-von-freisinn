# Alle 12 Fächer-Überschriften. left, center oder right.
# left: linker Rand des Textrahmens, right: rechter Rand des Fließtexts,
# center: mittig über dem Textrahmen.
HEADING_ALIGN = "right"

FAN_GROUPS_OVERRIDES = {
    # Rechter Rand der gesetzten Fließtextzeile.
    "dm-04k": {"heading_ink": True},
    "dm-05k": {"heading_ink": True},
    # „Das Gesetz sichert den fairen Rahmen“: eine halbe Texthöhe mehr oberhalb.
    # Basis ist 1.5, plus 0.5. Rechter Rand am Fließtext.
    "dm-04g": {
        "y_nudge_after_blocks": 2.0,
        "heading_ink": True,
    },
    "dm-06g": {"heading_ink": True},
    # „Das Geld kauft unser Denken“
    "dm-06k": {"heading_align": "center"},
    # „Die Wirtschaft trägt den Staat“, linker Rand des Kurztexts
    "dm-05g": {"heading_align": "left"},
    # zentriert
    "dm-03k": {"heading_align": "center"},
    "dm-02k": {"heading_align": "center"},
    "dm-01g": {"heading_align": "center"},
    # linksbündig am Kurztext
    "dm-01k": {"heading_align": "left"},
    "dm-02g": {"heading_align": "left"},
}
