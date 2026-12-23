# Emergency Dispatcher — Test Branch

This branch is the safe development and testing copy of the game.

## Branch roles

- `main` — production version. Keep this branch stable.
- `Test` — staging version. Put new features, fixes and experiments here first.

## Normal development workflow

1. Make changes on `Test` only.
2. Run the GitHub Actions checks and test the game before release.
3. Fix any problems on `Test` and repeat the checks.
4. When the changes are approved, open a pull request from `Test` into `main`.
5. Review the changes and merge the pull request to release them.
6. Do not commit experimental work directly to `main`.

## Important

Git branches keep the source files separate while sharing one repository. The files at the repository root on `main` and `Test` are independent versions of the game.

A GitHub branch or file page is source code, not a playable website. A separate test website requires a separate Pages deployment destination; the existing production Pages site must not be overwritten by test deployments.

## Useful links

- Production source: https://github.com/BluNovarIX/Emergency-Dispatcher/tree/main
- Test source: https://github.com/BluNovarIX/Emergency-Dispatcher/tree/Test
- Compare Test against main: https://github.com/BluNovarIX/Emergency-Dispatcher/compare/main...Test
- Start a release pull request: https://github.com/BluNovarIX/Emergency-Dispatcher/compare/main...Test?expand=1
