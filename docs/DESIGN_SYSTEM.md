# UniSync AI — V3 Design System

## 1. Design Tokens (`app/static/css/base.css`)
- **Primary (`--ink`)**: `#25164D`
- **Accent (`--accent`)**: `#7962C3`
- **Mint (`--mint`)**: `#B8F3E4` (`--mint-deep`: `#145A4F`)
- **Canvas (`--canvas`)**: `#F5F4F9`
- **Surface (`--surface`)**: `#FFFFFF`
- **Border / Divider (`--line`)**: `#E7E4F0`
- **Radius (`--radius`)**: `16px`
- **Elevation**: `--shadow-sm` (`0 2px 10px rgba(37,22,77,0.05)`), `--shadow-md` (`0 10px 28px rgba(37,22,77,0.10)`)

## 2. Shared Components
- **`.v3-hero-card`**: Deep purple gradient (`#25164D` → `#452B8A`) Next Class hero card with `.v3-hero-countdown`, `.v3-hero-pill`, `.v3-hero-btn`, and `.v3-hero-ghost`.
- **`.v3-list` / `.v3-list-row`**: Grouped list rows separated by subtle hairlines instead of wrapping every item in a separate bordered card.
- **`.v3-fab`**: Mobile Floating Action Button (`54×54`, bottom-right above `.mobile-bottom-nav`, safe-area aware, auto-hidden when any `<dialog open>` is visible).
- **`.v3-progress-strip`**: Compact single-row progress bar + summary replacing oversized 4-card stat grids.
- **`.v3-chat-wrap` / `.v3-chat-bubble`**: Conversational AI layout (`is-ai` / `is-user`) with `.v3-chip-row` prompt chips.
- **`.mobile-more-sheet`**: Slide-up bottom sheet for secondary modules on mobile (`<= 800px`), replacing duplicate hamburger drawers.
- **Motion**: `150–250ms` `transform` / `opacity` transitions (`fadeSlideIn`, `sheetSlideUp`, `dialogScaleIn`, button `:active` press), disabled automatically under `@media (prefers-reduced-motion: reduce)`.
