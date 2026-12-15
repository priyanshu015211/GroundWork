# GroundWork / Editorial Burgundy design system

This is a frontend-only visual update based on the approved Burgundy / Blush Pink / Chartreuse reference. No research engine, providers, database, export, evidence validation, or API behavior is replaced.

## Identity

| Token | Value | Purpose |
|---|---|---|
| Burgundy | `#641632` | Primary product accent, headings, report controls |
| Deep burgundy | `#490C25` | Global header, elevated title band, body text |
| Blush pink | `#FFF0F0` | Application canvas and soft backgrounds |
| Chartreuse | `#E4EB85` | Primary CTA, navigation feedback, source citation pills |
| Warm cream | `#FFFAF7` | Reading surfaces and content cards |

Headings use a system serif stack; all controls use the existing sans-serif UI stack. No remote fonts or image dependencies are added. Status greens and reds are semantic feedback, not brand colors.

## Layout and features

- Full-width burgundy top bar with real Overview, History, and Evaluation navigation on desktop.
- Original mobile navigation drawer stays intact.
- Selected editorial homepage: "Put a question to work.", three curated research cards with responsive SVG color waves, and recent research.
- Shared visual language across report, evidence, sources, research map, activity, history, evaluation, dialogs, and command palette.
- Preserved `Ctrl+K` quick search, reading focus mode, demo startup, report exports, session history, and provider controls.
- Mobile cards stack vertically and report sidebars become a single readable column.
- Source IDs and the "quote matching is not proof of correctness" limitation remain unchanged.

## Installation and rollback

The installer adds one new component `WelcomeEditorial.jsx`, one new stylesheet `studio-burgundy.css`, a small header navigation change in `App.jsx`, and an import in `main.jsx`. It backs up edited originals to a timestamped sibling folder next to your GroundWork repository.

Rollback using that backup folder (copy back its original App.jsx, main.jsx, and index.html), remove the new WelcomeEditorial import and stylesheet import if needed, and remove the two added files. Git can also revert the UI commit once it has been committed.

## Verification

- Backend unit and integration tests: 64 passed in the work environment.
- Frontend JavaScript unit tests: 6 passed.
- React JSX parsed without errors using TypeScript's JSX parser; CSS parsed with PostCSS.
- Representative desktop (1672px, 1512px), tablet (820px) and mobile (390px) layouts were checked using the exact theme CSS with static semantic markup; no horizontal overflow.
- **A full Vite production build could not be run here:** the npm registry returned DNS `EAI_AGAIN`, so production build must be run on your machine or Render after dependency installation.

Static preview screenshots in the delivery package demonstrate the look using the shipped stylesheets; they are not screenshots of a built React app or a new public deployment.
