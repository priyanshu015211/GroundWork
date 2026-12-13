# GroundWork Studio — UI Refresh

This update is intentionally frontend-only. No research engine, API contract, database schema, environment variable, Dockerfile, or Render configuration has changed. Your existing deployment continues to use the Dockerfile's `npm ci && npm run build` step.

## What's changed

- **Research-first landing page:** stronger editorial headline, dark pine hero, prominent launch actions, illustrated evidence pathway, and three feature pillars.
- **Readable report workspace:** clearer title hierarchy, larger report body text, high-contrast executive summary, individual metric cards, segmented tabs, and more legible evidence quotations.
- **Navigation:** high-contrast dark sidebar, sticky product bar, and a `New research` button available throughout the app.
- **Quick actions:** click the top-bar search control or press `Ctrl+K` (Windows/Linux) or `Cmd+K` (macOS). Search navigation, demo cases, and recent runs. Press Enter for the first result, Escape to close.
- **Reading focus mode:** from an open research report, use the `Focus` toolbar action to hide navigation and expand the content area. Select `Exit focus` to return.
- **Responsive layout:** dashboards, cards, report, tabs, and dialogs now adapt to narrow screens without horizontally overflowing.
- **Accessibility:** keyboard-supported search dialog, visible focus indicators, labelled icon-only mobile actions, existing Escape-to-close modal behavior, and reduced-motion support.

## Changed paths

```
frontend/index.html
frontend/src/App.jsx
frontend/src/main.jsx
frontend/src/components/Primitives.jsx
frontend/src/components/Workspace.jsx
frontend/src/components/CommandPalette.jsx  (new)
frontend/src/studio-v2.css                (new)
docs/UI_REFRESH.md                       (new)
```

`studio-v2.css` is imported **after** the legacy stylesheet and contains the visual refresh in a separate, maintainable layer. It requires no new npm packages.

## Verification

- Python backend: **64 tests passed**.
- Existing frontend utility tests: **6 passed**.
- JSX syntax transpilation: no syntax errors in modified components.
- CSS parsed successfully.
- Isolated browser harness rendered the updated React components using the existing bundled React runtime and mocked same-shape API responses. Verified: landing page, quick-action filtering and navigation, demo launch, report rendering, focus toggle, evidence tab, and 390px mobile layout. No browser JavaScript errors observed; mobile document width equalled viewport width.

**Known limitation:** A fresh `npm ci` and Vite production build could not be executed in the verification environment because npm registry DNS was unavailable. The source is unchanged in dependency requirements, and Render's Docker build runs `npm ci` and `npm run build` after pushing. Review Render's build logs and smoke-test the new deployment before describing the update as live.

## Apply to the current Git repository

From the repo root in PowerShell:

```powershell
# Save the patch file inside the GroundWork folder.
git apply --check GroundWork-UI-Refresh.patch
git apply GroundWork-UI-Refresh.patch

cd frontend
npm ci
npm run build
npm test
cd ..

# Preview locally with your existing FastAPI backend.
python -m uvicorn server.app:app --host 127.0.0.1 --port 8000
```

After confirming that the UI works, use a second terminal to commit and push:

```powershell
git add frontend/index.html frontend/src/App.jsx frontend/src/main.jsx frontend/src/components/Primitives.jsx frontend/src/components/Workspace.jsx frontend/src/components/CommandPalette.jsx frontend/src/studio-v2.css docs/UI_REFRESH.md
git commit -m "feat(ui): refresh research studio and add quick actions"
git push origin main
```

If `git apply --check` reports that the patch does not apply, **do not force it**. First run `git status` and check for locally edited frontend files. The overlay ZIP contains the same changed files, but review differences before overwriting your work.

## Public demo checklist

1. Home page shows the new hero, feature strip, and three demo cards.
2. `Ctrl+K` opens quick actions and Enter navigates to the first result.
3. Launch RAG vs fine-tuning and open a report citation.
4. Toggle focused reading mode on and off.
5. Switch through Evidence, Sources, Research map, and Activity.
6. Test a narrow mobile viewport and the slide-out navigation.
7. Export a report and verify the health endpoint.

The curated demos remain demo-only. Evidence quotation matching should not be described as factual verification.
