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
        "y_nudge_last_blocks": 1.0,    # eine Texthöhe nach unten
        "x_nudge_last_frac": -0.2,     # 0,2 Textbreiten nach links
    },
    # „Die Wirtschaft ermöglicht das Leben“: 0,7 Texthöhen nach oben
    "dm-06g": {
        "heading_ink": True,
        "y_nudge_last_blocks": -0.7,
    },
    # „Das Geld kauft unser Denken“
    "dm-06k": {"heading_align": "center"},
    # „Die Wirtschaft trägt den Staat“, linker Rand des Kurztexts
    "dm-05g": {"heading_align": "left"},
    # zentriert
    "dm-03k": {"heading_align": "center"},
    "dm-02k": {"heading_align": "center"},
    # „Der Staat bewahrt die Freiheit des Einzelnen“: eine, dann eine halbe Texthöhe nach oben
    "dm-03g": {"y_nudge_last_blocks": -1.5},
    # „Sachkenntnis prägt das Recht“: eine, eine halbe, dann noch eine Texthöhe nach oben
    "dm-01g": {
        "heading_align": "center",
        "y_nudge_last_blocks": -2.5,
    },
    # linksbündig am Kurztext
    "dm-01k": {"heading_align": "left"},
    # „Fähigkeiten befruchten die Wirtschaft“: 1,2, dann eine halbe Texthöhe nach oben
    "dm-02g": {
        "heading_align": "left",
        "y_nudge_last_blocks": -1.7,
    },
}
