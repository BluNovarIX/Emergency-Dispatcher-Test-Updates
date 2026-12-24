# Release security and source-code protection

**Project:** Emergency Dispatcher  
**Public identity:** BluNovarIX  
**Current owner intention:** individual creator, personally  
**Reviewed:** 23 December 2026

## Current position

The current Emergency-Dispatcher-Test repository is public and contains the readable game source in index.html. GitHub Pages serves a browser application, so visitors can inspect the downloaded HTML, CSS and JavaScript. The game also loads pinned MapLibre libraries from unpkg and fetches public datasets and map/routing/search services.

**This means the current test source is not confidential.** A copyright notice and an obfuscated build do not make code secret while the original readable source remains publicly available in the same repository. Do not treat minification or obfuscation as copy prevention.

The current code review found:
- local browser storage for game saves and preferences;
- no creator-operated account backend or cloud-save service;
- no in-game payment processing;
- no creator-installed analytics or advertising scripts;
- third-party requests for map styles/tiles, facility datasets, place search and road routing;
- no invocation of the browser's device-geolocation API in the current game flow.

## Recommended release architecture

1. Keep the canonical source repository private. It should contain editable source, design files, development notes and unreleased assets.
2. Publish only a generated release build to a separate deployment repository or hosting service. The deployment repository should not contain the original development source, source maps, secrets or editable assets that are not intended for public distribution.
3. Use a reproducible build pipeline. Minification and obfuscation may deter casual copying of client code, but should be treated as a speed bump, not security.
4. Move valuable rules, entitlement checks, account data, saved progression, payment validation and any secret keys to a server-side service if/when accounts or paid features are introduced. Never put private API keys or signing secrets in browser JavaScript.
5. Pin third-party dependency versions, retain their licence notices, review updates and avoid adding untrusted scripts.
6. Keep dated offline backups and tagged release archives. Record the origin and licence of each external library, map service, dataset, font, sound and image.
7. Add automated checks to release builds: JavaScript syntax validation, dependency/licence inventory, secret scanning and a manual mobile-browser smoke test.

## Actions not performed

The current GitHub connection can edit repository files, but it does not provide permission to change repository visibility or create a new private repository. The public test repository has therefore **not** been made private. No obfuscation step has been added because it would create a misleading sense of protection while readable source remains public.

Before the public commercial launch, create a private source repository under the creator's GitHub account, confirm its visibility and access, then configure a deployment workflow that publishes only the build output. GitHub Pages availability for private repositories depends on the account plan; a separate public deployment repository may be used if necessary.

## No licence grant

Unless a separate written licence is published, the creator does not grant a general licence to copy, modify, redistribute or commercially exploit original Emergency Dispatcher material. Public visibility of a GitHub repository is not a transfer of copyright. Third-party components remain under their own licences.
