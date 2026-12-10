---
version: 1
slug: "mobile-app-tsx"
primary_target: "mobile/App.tsx"
related_targets: []
---

Scope: the whole Expo app (Inicio, Receta, Lista de compras, Historial, Promos). Mode: operate.
Audience/job: porteño home cook on the phone, from "what do I eat" to "what I buy and where" in seconds.
Constraints: portions/quantities logic owned by another workstream; no data-source labels; speed first.

## Direction contract
THESIS: Prices are the product, so they read like the supermarket shelf. Refuses the cream + orange + soft food-blog look.
OWN-WORLD: Neutral góndola gray #F4F3EF ground, white cards, near-black #121212 ink and primary buttons, shelf-tag yellow #FFD93B only on prices and the "más barato" / selected-day states, green #1F7A3A for health and savings. Barlow Condensed for headings and every price numeral; Inter for body. Photos top-down on pure white, catalog style.
STORY: User types or taps a dish, sees a clear recipe with macros and what to buy, then the stores ranked with a yellow tag on the best total and today's bank discount.
FIRST VIEWPORT: Inicio: condensed 46 pt "¿Qué comés hoy?", one-line subtitle, white search field with black go button, people stepper row, "Ideas para hoy" segmented chips, 2x2 white photo tiles. Primary action is the go button.
FORM: candidate 1 of 7 (góndola shelf tag), chosen by the user over the assigned "bolsa de feria" direction. seed:12be299f53a5f492
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
