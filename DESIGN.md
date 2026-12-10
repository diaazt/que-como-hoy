# Design: "Góndola"

The app looks like a well-kept supermarket shelf: neutral gray ground, white cards, black ink, and the yellow shelf price tag. Prices are the product, so they read like the tag at the góndola. Chosen by Tomas on 2026-12-10 over a cobalt "feria" direction.

Tokens live in `mobile/src/theme.ts`. Shared pieces live in `mobile/src/ui.tsx`.

## Color

| Token | Hex | Use |
|---|---|---|
| `bg` | `#F4F3EF` | Screen ground |
| `card` | `#FFFFFF` | Cards, inputs, photo backgrounds |
| `ink` | `#121212` | Text, primary buttons, selected chips |
| `muted` | `#5C5B55` | Secondary text (6.3:1 on `bg`) |
| `faint` | `#7D7C75` | Placeholders, strike-throughs |
| `line` / `border` | `#E8E6DF` / `#D9D7CF` | Dividers, toggle outlines |
| `tag` | `#FFD93B` | **Only** prices that win (cheapest or recommended store, selected promo day) and promo badges |
| `green` / `greenSoft` | `#1F7A3A` / `#E3F1E6` | Health, savings, "ya lo tengo" |
| `warn`, `online` | | Missing products, online-only prices |

The yellow is scarce on purpose. A screen with more than one or two yellow tags has lost its meaning.

## Type

- **Barlow Condensed** 700/800 (`fonts.display`, `fonts.displayHeavy`) for screen titles, section headings and every price or number (macros, steppers, totals). Prices use tabular numbers.
- **Inter** 400 to 700 for everything else: body, labels and buttons.
- Sizes: screen title 42 to 46, recipe title 38, section heading 28 to 30, body 15 to 16, meta 13, floor 12.

## Components

- `PriceTag`: condensed number with a small "$". Yellow when highlighted (it can carry a small uppercase label such as "el más barato"), gray `bg` otherwise. There is also a small size for product rows.
- `PrimaryButton`: black, 56 tall, radius 14, white semibold text.
- `BackButton`: white 44 circle with a drawn chevron, plus a shadow when it floats over a photo.
- `ArrowRight`, chevron and the close X are drawn with Views, never text glyphs.
- Cards: white, radius 16, no borders, no shadows except the search field and floating controls.
- Chips and toggles: radius 8 to 10, never pills, except "Mi historial".

## Photos

- Dishes and ingredients are top-down shots on pure white seamless background, catalog style (`backend/app/services/images.py` PROMPT, `IMAGE_VERSION = 2`, quality low to save money). Ingredient photos are no longer generated: ready-made ones in `backend/app/assets/ingredients`, Open Food Facts, or an empty tile.
- Bundled dish photos (`mobile/assets/dishes`) are 640 px and ingredient seeds (`backend/app/assets/ingredients`) are 384 px. All of them are AI generated with the same prompts as the server.
- Photos sit inside white tiles with a 1 px `line` border, so the white background merges with the card.

## Layout

- 20 pt side padding, 10 to 16 between cards, 24 between recipe sections.
- Recipe: full-bleed photo, then the content sheet slides over it with 24 pt top corners.
- Shopping: one card per store with the name, address and distance on the left and the `PriceTag` on the right. The footer row has the toggle for the products ("Ver los N productos") and "Cómo llegar".
