# Execution Autopsy — Design System & Anti-Slop Rules (`DESIGN.md`)

Synthesized from **Impeccable** (`pbakaus/impeccable`), **Hallmark** (`Nutlope/hallmark`), **ui-ux-pro-max** (`nextlevelbuilder/ui-ux-pro-max-skill`), and **Modern Web Guidance**.

## 1. Non-Negotiable Anti-Slop Laws
1. **Zero Nested Cards-in-Cards:** Never place rounded bordered KPI tiles inside rounded bordered container cards. Use `1px` full-bleed structural hairlines, clean spatial separation, and borderless alignment grids.
2. **Single-Accent Discipline:** Restrict primary brand emphasis to ONE purposeful accent per surface (`#10B981` Emerald in Preset A, `#0F4C81` Editorial Cobalt in Preset B, `#F59E0B` Signal Amber in Preset C). Reserve semantic status colors strictly for execution states (`FAIR`, `THIN-BOOK`, `ROUTING-LEAK`, `SANDWICH-PATTERN`, `INCOMPLETE`).
3. **No Pure `#000000` OLED Smearing:** Dark surfaces use calibrated carbon/obsidian steps (`#07080A`, `#0B0C0F`, `#0F1218`) with soft `#EDEDEF` primary ink and `#939BB0` muted ink maintaining >= 4.5:1 WCAG contrast.
4. **Vector Iconography Only:** Never emit ASCII/Unicode emoji icons (`✓`, `◐`, `⇄`, `⚔`) in production UI. Every state chip pairs a crisp `lucide-react` icon with explicit text (WCAG 1.4.1).
5. **Strict `tabular-nums`:** Every USD figure, bps metric, slot number, timestamp, and table column enforces `font-variant-numeric: tabular-nums` and right-aligned numeric columns.
6. **Motion With Purpose:** Use `motion/react` (`framer-motion`) spring physics for tab `layoutId` indicators, interactive Execution Dissection transitions, proportional leakage bars, Magic UI `NumberTicker`, and a single restrained `BorderBeam` on the Actionable Retention Directive.
7. **Accessible Platform Primitives:** Native `<dialog closedby="any">` for the Receipt Drawer with `overscroll-behavior: contain` and pointer-position light-dismiss fallback; semantic `<table>` inside `role="region"` with `container-type: inline-size` and `@container` responsive mobile stacking.
8. **Mandatory Disclosures:** Always render **"Data by CoinGecko API"** attribution and the computed-verdict disclaimer (*"FAIR, THIN-BOOK, ROUTING-LEAK, SANDWICH-PATTERN, and INCOMPLETE are deterministic verdicts computed by Execution Autopsy, not CoinGecko API fields."*).
