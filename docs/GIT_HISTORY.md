# Commit history and publishing

This repository is a **reconstructed feature-level commit history**, created from the original GroundWork starter archive and the completed GroundWork release. The commits are organized by distinct subsystem changes so reviewers can navigate the implementation; they do **not** represent the actual chronological sequence of development. No author dates were backdated.

## Publish to GitHub

1. Open a shell in this project directory.
2. Check the repository identity with `git log -1 --format="%an <%ae>"`. These reconstructed commits were created with `Priyanshu Bhagat <priyanshu015211@users.noreply.github.com>`; GitHub attribution depends on whether this email is verified for the account. For a different address, update the history before publishing.
3. Create an **empty** GitHub repository (do not initialize it with a README).
4. `git remote add origin https://github.com/YOUR-USERNAME/GroundWork.git`
5. `git push -u origin main`

The original starter snapshot appears in the first commit. `frontend/dist/` is intentionally excluded from Git because it is a generated build artifact; the distributed ZIP includes it for the Python-only quickstart. Run `cd frontend && npm ci && npm run build` after cloning a Git repository. No provider credentials should be committed.

## Design

The commits group baseline infrastructure, typed domain contracts, adapters, retrieval and provenance verification, persistent API orchestration, modular React UI, tests, delivery configuration, and documentation. Intermediate checkpoints are historical implementation slices, not separately certified releases. Check out `main` for the verified final code.
