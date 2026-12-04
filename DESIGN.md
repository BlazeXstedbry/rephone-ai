# REPHONE AI — NEXUS
## Master Spatial Design System & Multi-Morph Architecture

**Tagline:** *"Technology has a value. Discover its universe."*  
**Supporting Message:** *"An intelligent ecosystem where technology, financial movement and mathematical intelligence meet."*

---

## 1. 7-Layer Spatial Background Architecture

| Layer | Element | Z-Index | Pointer Events | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **1** | `body.nx-universe` | Base | Auto | Warm cream (`#FBF8F3`) or Deep Ink (`#171B24` in Model Lab) base canvas |
| **2** | `.nx-aurora-layer` + `.nx-cursor-light` | `0` | `none` | Multi-colour coral/emerald/gold/rose ambient lighting + pointer-tracked radial glow |
| **3** | `#nx-currency-canvas` | `1` | `none` | Continuous 3-layer fictional engraved financial slips rain |
| **4** | `.nx-side-gallery` (Left & Right) | `10` | `none` | Sticky parallax 3D smartphone, lens, chip, and circuit SVG sculptures |
| **5** | `#nx-particle-canvas` | `2` | `none` | ParticleMorph ambient constellation & pointer-attracting nodes |
| **6** | `.nx-stage-shell` Center Stage | `10` | Auto | Asymmetrical working surfaces, tactile controls, and SVG data charts |
| **7** | `header` Floating Capsule Nav | `40–50` | Auto | Translucent glass nav capsule, `#moreToolsMenu`, and `#mobileDrawer` |

---

## 2. Constant Currency Rain Specification (`#nx-currency-canvas`)

- **Appearance**: Custom fictional engraved paper slips (`NX###` serials, inner guilloche frame, geometric medallion, fine horizontal engraving lines). No real banknotes, portraits, or cartoon coins.
- **3 Depth Layers**:
  - *Background (52%)*: Small scale (`0.55–0.80x`), slow descent (`0.28 px/frame`), `7.5%` base alpha.
  - *Middle (36%)*: Medium scale (`0.85–1.15x`), `0.52 px/frame`, `11.5%` base alpha.
  - *Foreground (12%)*: Larger scale (`1.15–1.50x`), edge-biased (`x` in outer 22% bands), `0.78 px/frame`, `14.5%` base alpha.
- **3-Stage Alpha Envelope**: Smooth fade-in (`0–14%` viewport height), center readability attenuation (`4–14%` opacity over center stage), and gradual bottom dissolve (`80–100%`).
- **Responsive & Accessibility**: Desktop `44` slips, Tablet `24`, Mobile `14`; pauses when `document.hidden`; renders static edge-faded slips under `prefers-reduced-motion: reduce`.

---

## 3. Multi-Morph Material Specifications

| Morph System | CSS / Engine | Where Used | Material & Colours | Depth & Animation | Trigger & Interaction | Performance |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **GlassMorph** | `.nx-glass`, `.nx-glass-dark` | Floating nav, Quick charts, Lab, Fair Deal, Retraining | `blur(20–22px)` + `saturate(135–140%)`, specular `1px` top edge | Mid-foreground (`z-10/40`) | Static / hover border shift | Single composite layer per panel |
| **LiquidMorph** | `.nx-liquid`, `.nx-liquid-ripple` | Hero ambient fields, Simulator/Lab/Math result panels | Organic `border-radius` flow (`13s` alternate) + pointer radial ripple | Ambient background + panel overlay | Continuous + pointer `--nx-lx/ly` | GPU `transform` + `border-radius`, disabled under reduced motion |
| **ParticleMorph** | `#nx-particle-canvas` | Global spatial field across all 11 screens | Screen-themed dots (`1.1–3.0px`) in Emerald/Coral/Gold/Turquoise | `z-2` between rain and UI | Continuous drift + gentle cursor attraction (`<190px`) | Single `<canvas>`, `dpr <= 2`, paused on hidden tab |
| **Skeuomorphism** | `.nx-skeuo-panel`, `.nx-skeuo-btn` | Price Simulator console, Overview Quick Console, More Tools btn | Warm bevel gradients, inset highlights, tactile press depression | Foreground interactive controls | `:active` 1px press | Pure CSS gradients |
| **Claymorphism** | `.nx-clay` | Side hardware callouts (`Tactile Calibration`, `Hardware Stack`) | Soft sculpted `28px` radius, dual outer/inner warm shadows | Side gallery depth | Parallax on desktop | Static CSS |
| **Neumorphism** | `.nx-neumorph`, `.nx-neumorph-inset` | Slider wells, Fair Deal inputs, Math Playground controls | Raised/recessed `#FBF8F3` / `#F4EDE2` shadows | Control surface | Slider input focus | Pure CSS |
| **Chromemorphism** | `.nx-chrome` | 3D Hero phone, Simulator phone, Advanced 3D Spec, XAI Price Object | Brushed metallic linear gradient + pointer-tracked radial specular | Elevated 3D perspective (`perspective(1300px)`) | `pointermove` updates `--nx-lx/ly` | CSS custom properties only |
| **IridescentMorph** | `.nx-iridescent` | Simulator 3D stage, Quick Console badge | Champagne → Mint → Coral → Rose gradient | Surface highlight | Static / hover | Pure CSS |
| **PaperMorph** | `.nx-paper` | Explorer cards, XAI waterfall, Dataset table, Market charts | Fine horizontal/vertical guilloche gridlines on `#FFFDF9` | Content card layer | Hover lift (`-translate-y-1`) | CSS `repeating-linear-gradient` |
| **Holographic** | `.nx-holo` | Side spec readouts (`6.7" LTPO`, `Matrix Solver`) | Dark emerald-to-ruby gradient with mint border glow | Side gallery | Parallax | Pure CSS |
| **Brutalist Accents** | `.nx-brutal-tag` | Section eyebrow badges across all 11 screens | `Source Code Pro` uppercase + `3px 3px 0` hard offset shadow | Header accent | Static | Pure CSS |
| **Polymorphic** | `.nx-polymorph` | Explorer cards & interactive tiles | Smooth `0.55s` cubic-bezier material/elevation shift | Card transition | Hover/focus | GPU `transform` |

---

## 4. Screen Identity & Component Inventory

- **Shared Runtime**:
  - `frontend/shared/css/design-tokens.css` — palette, semantic series colours, radii, elevation, motion, pointer variables
  - `frontend/shared/css/nexus.css` — atmosphere, three-zone stage, materials, galleries
  - `frontend/shared/css/nexus-effects.css` — controls, chart system, tables, statuses, tooltips, pipeline stages
  - `frontend/shared/js/nexus-tailwind.js`
  - `frontend/shared/js/currency-rain.js`
  - `frontend/shared/js/particle-engine.js`
  - `frontend/shared/js/device-environment.js`
  - `frontend/shared/js/nexus-charts.js`
  - `frontend/shared/js/nav.js`
  - `frontend/shared/js/api.js`
  - `frontend/shared/js/nexus-universe.js` and `frontend/shared/css/morph-base.css` are legacy and no longer referenced.

---

## 5. Chart Design System

| Concern | Rule |
| :--- | :--- |
| Geometry | `viewBox` width equals the measured container width, so type and strokes keep their real pixel size from 360 px to 1680 px |
| Series | Line, scatter, bars, waterfall; semantic colours (OLS tangerine/coral/gold, GD emerald/mint/turquoise, Advanced jade/champagne, XAI emerald/coral/gold, Depreciation coral/emerald, Fair Deal emerald/amber/ruby) |
| Axes | Unit-aware labels and tick formats (`₹`, `k`, `%`, `years`); optional zero rule for residual views |
| Interaction | One shared tooltip, legend buttons toggle series, arrow keys move a keyboard readout, pointer trail on the GD loss curve |
| Annotation | Convergence marker, best-exit window, band and note slots — annotations never alter the underlying series data |
| Responsiveness | Charts re-measure through a debounced `ResizeObserver`; mobile charts keep horizontal legends and shortened tick sets |
| Motion | Series animate in with a short draw; convergence replays on demand; reduced motion renders the final frame |
- **11 Distinct Screens**:
  1. `overview_rephone_ai/code.html` (`overview`)
  2. `price_simulator_rephone_ai/code.html` (`simulator`)
  3. `advanced_valuation_rephone_ai/code.html` (`advanced`)
  4. `fair_deal_detector_rephone_ai/code.html` (`fairdeal`)
  5. `depreciation_simulator_rephone_ai/code.html` (`depreciation`)
  6. `model_laboratory_rephone_ai/code.html` (`laboratory`, dark theme)
  7. `explainable_ai_rephone_ai/code.html` (`explainable`)
  8. `dataset_explorer_rephone_ai/code.html` (`dataset`, wide table layout)
  9. `market_intelligence_rephone_ai/code.html` (`market`, wide observatory layout)
  10. `mathematical_playground_rephone_ai/code.html` (`math`)
  11. `model_retraining_rephone_ai/code.html` (`retraining`)
