# ADR-018 — Conditional releases

Status: Accepted; amends the patch-by-default rule of [ADR-012](012-semantic-release-tags.md) and the build-per-main-commit behavior of [ADR-011](011-container-release-pipeline.md).

Date: 2026-12-15

## Context

Every push to `main` that passed checks built an image and allocated at least a patch version, so documentation, tooling, CI and test merges produced new releases with an unchanged application.

## Decision

After the first release, `infra/release/publish.py` publishes only when the range from the latest stable tag to the tested commit satisfies both rules:

1. **Paths:** a changed file is part of the image: `backend/`, `frontend/`, `Dockerfile`, `.dockerignore`, `pyproject.toml` or `uv.lock`; Markdown files are ignored.
2. **Types:** a commit in the range uses `feat`, `fix`, `perf`, `refactor`, `build` or `revert`, or carries a breaking marker. `docs`, `chore`, `test`, `ci` and `style` alone never release.

Otherwise the job succeeds, records "No release" in the step summary and does not authenticate to or write to the registry or create a tag. No `sha-<commit>` image is built for skipped merges. Skipped commits stay in the range of the next release, so version selection is unchanged. A commit that already has a release tag is still verified on rerun. The first release is unconditional. Dependency bumps that must ship use `build(deps):` or `fix(deps):`.

## Alternatives

Type-only filtering ships empty releases for `feat:` on docs and ignores mistyped app changes only by commit text; path-only filtering releases `chore:` code changes. Manual dispatch needs a person for each release. release-please or semantic-release add a dependency and a release PR flow for a bounded policy.

## Consequences

A mistyped squash-merge subject (for example `chore:` on application code) skips a release until a later releasable commit lands. Image-affecting files outside the path list would need the list updated in `APP_PATHS`/`APP_FILES`. Immutable digest and tag guarantees are unchanged.

## Validation

`infra/release/test_publish.py` covers docs/tooling paths, non-releasable types on app code, releasable types and paths, accumulation of skipped commits, and a skipped publish with no registry or tag calls. Real GHCR publishing remains a first-push acceptance gate.
