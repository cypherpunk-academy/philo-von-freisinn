# Alle 12 Fächer-Überschriften. left, center oder right.
# left: linker Rand des Textrahmens, right: rechter Rand des Fließtexts,
# center: mittig über dem Textrahmen.
HEADING_ALIGN = "right"

# Unteres Gesundheits-Dreieck mit den sechs Halbkreisen: in die Mitte
# des Freiraums zwischen den Fächertexten (weiter nach rechts).
GESUND_PANEL_DX = 220.0
# Leitprinzipien im Dreieck, je Wort Δx (positiv = rechts).
# Gleichheit / Freiheit: 0 = natürlicher Kantenabstand wie im Generator
# (anliegend, ohne Überdecken). Brüderlichkeit etwas nach links.
INNER_GESUND_DX = {
    "Gleichheit": 0.0,
    "Freiheit": 0.0,
    "Brüderlichkeit": -45.0,
}
# Steiner-Hauptsatz („Das Heil einer Gesamtheit …“) weiter nach links
# (zusätzliche Buchstabenbreiten „n“ zur Basis HAUPTSATZ_X_LEFT_LETTERS).
HAUPTSATZ_X_LEFT_LETTERS = 6

FAN_GROUPS_OVERRIDES = {
    # Rechter Rand der gesetzten Fließtextzeile.
    # „Die Politik führt Krieg für die Wirtschaft“: eine Titelzeile nach unten,
    # zusammen mit den sieben Texten.
    "dm-04k": {"heading_ink": True, "heading_nudge_lh": 1.0, "blocks_nudge_lh": 1.0},
    # „Die Wirtschaft kauft die Politik“: eine Titelzeile nach unten,
    # zusammen mit den sieben Texten. Dazu eine Texthöhe nach unten
    # (zwei halbe) und 10 % der Textbreite nach links, Überschrift und Texte gemeinsam.
    "dm-05k": {
        "heading_ink": True,
        "heading_nudge_lh": 1.0,
        "blocks_nudge_lh": 1.0,
        "y_nudge_last_blocks": 1.0,
        "x_nudge_last_frac": -0.1,
    },
    # „Das Gesetz sichert den fairen Rahmen“: eine halbe Texthöhe mehr oberhalb.
    # Basis ist 1.5, plus 0.5. Rechter Rand am Fließtext.
    "dm-04g": {
        "y_nudge_after_blocks": 2.0,
        "heading_ink": True,
        "y_nudge_last_blocks": 1.0,    # eine Texthöhe nach unten
        "x_nudge_last_frac": -0.2,     # 0,2 Textbreiten nach links
    },
    # „Die Wirtschaft ermöglicht das Leben“: 0,7 Texthöhen nach oben.
    # Nur die Überschrift, zentriert über dem Textrahmen.
    "dm-06g": {
        "heading_ink": True,
        "heading_align": "center",
        "y_nudge_last_blocks": -0.7,
    },
    # „Das Geld kauft unser Denken“: eine Titelzeile nach unten,
    # zusammen mit den sieben Texten. Dazu Überschrift und Texte
    # 20 % der Textbreite nach rechts und 1,5 Texthöhen nach oben.
    "dm-06k": {
        "heading_align": "center",
        "heading_nudge_lh": 1.0,
        "blocks_nudge_lh": 1.0,
        "x_nudge_last_frac": 0.2,
        "y_nudge_last_blocks": -1.5,
    },
    # „Die Wirtschaft trägt den Staat“: Überschrift wieder linksbündig
    # über dem Text, ohne seitlichen Versatz.
    "dm-05g": {
        "heading_align": "left",
    },
    # „Die Politik bestimmt, was wir wissen sollen“: zwei Titelzeilen nach unten,
    # zusammen mit den sieben Texten.
    "dm-03k": {"heading_align": "center", "heading_nudge_lh": 2.0, "blocks_nudge_lh": 2.0},
    # „Der Geist erfindet Bedürfnisse“: zwei Titelzeilen nach unten,
    # zusammen mit den sieben Texten. Dazu 15 % der Textbreite nach rechts,
    # Überschrift und Texte gemeinsam.
    "dm-02k": {
        "heading_align": "center",
        "heading_nudge_lh": 2.0,
        "blocks_nudge_lh": 2.0,
        "x_nudge_last_frac": 0.15,
    },
    # „Der Staat bewahrt die Freiheit des Einzelnen“: eine, dann eine halbe Texthöhe nach oben.
    # Überschrift linksbündig am Kurztext.
    "dm-03g": {"heading_align": "left", "y_nudge_last_blocks": -1.5},
    # „Sachkenntnis prägt das Recht“: eine, eine halbe, dann noch eine Texthöhe nach oben.
    # Überschrift linksbündig am Kurztext.
    "dm-01g": {
        "heading_align": "left",
        "y_nudge_last_blocks": -2.5,
    },
    # „Die Ideologie wird zum Gesetz“: zwei Titelzeilen nach unten,
    # zusammen mit den sieben Texten. Linksbündig am Kurztext.
    "dm-01k": {"heading_align": "left", "heading_nudge_lh": 2.0, "blocks_nudge_lh": 2.0},
    # „Fähigkeiten befruchten die Wirtschaft“: 1,2, dann eine halbe Texthöhe nach oben
    "dm-02g": {
        "heading_align": "left",
        "y_nudge_last_blocks": -1.7,
    },
}
