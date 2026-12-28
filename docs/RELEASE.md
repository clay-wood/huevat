# Releasing Huevat

The latest published version is 0.2.0, released on December 27, 2026 (America/Chicago) by
[run 52200720136](https://github.com/clay-wood/huevat/actions/runs/52200720136).
The Julia package has its own version, 0.1.0 at first, and is not registered yet.

Maintainer: **Clay Wood** — **clayewood@gmail.com**.

## Published release: 0.1.0

Published on October 26, 2026 (America/Chicago), first to
[TestPyPI](https://test.pypi.org/project/huevat/0.1.0/) and then to
[PyPI](https://pypi.org/project/huevat/0.1.0/).
[Release workflow run 40424052885](https://github.com/clay-wood/huevat/actions/runs/40424052885)
completed successfully for source commit
`39f1ab0a8ae2067b9abe66e657eda53e4dc0e89b`. Both indexes contain the same
archives. Each index verification matched their hashes to the retained build
artifacts and installed the published wheel in a clean environment.

| Archive | Bytes | SHA-256 |
| --- | ---: | --- |
| `huevat-0.1.0-py3-none-any.whl` | 1,931,255 | `6b81403bea8ad5114c4a818d1ea1e5a6cd06b6a1bfba11decf02a42b4cdf0e09` |
| `huevat-0.1.0.tar.gz` | 2,101,990 | `2008f3cbb26461b1b98160db28318365c63c75bef5ea55cab0cca07c64438fd3` |

All 21 release jobs passed: build/package checks, fifteen independent extra
installations across Ubuntu, Windows and macOS, minimum dependency versions
on Python 3.10, and publication/verification on both indexes. Ordinary CI also
passed on the release commit. The live PyPI description renders the README
and loads all six product images.

Both account setups and Trusted Publishers are configured. Future versions
use the release sequence below; ordinary pushes do not publish.

## First-time account setup

Create and verify accounts on [PyPI](https://pypi.org/account/register/)
and [TestPyPI](https://test.pypi.org/account/register/), and enable two-factor
authentication. The two services have separate accounts and project databases.

In each account's publishing settings, add a pending GitHub Trusted Publisher:

| Setting | TestPyPI | PyPI |
| --- | --- | --- |
| Project name | `huevat` | `huevat` |
| GitHub owner | `clay-wood` | `clay-wood` |
| Repository | `huevat` | `huevat` |
| Workflow filename | `release.yml` | `release.yml` |
| Environment | `testpypi` | `pypi` |

The first successful upload creates the project through its pending publisher.
No long-lived package-index token is required. Accounts, verification,
two-factor authentication and publisher authorization must be ready before
running the publication jobs.

## Release sequence

1. Set the version in `src/huevat/_version.py`. Distribution metadata imports
   that same version; do not maintain a second version in `pyproject.toml`.
   Set the same `version` in `CITATION.cff`, add `date-released: YYYY-MM-DD`
   there, and take "Not released yet" out of `docs/RELEASE_NOTES.md`.
2. Commit and push the release changes, and confirm the normal CI workflow
   succeeds on Ubuntu, Windows and macOS.
3. Open the **Release to TestPyPI then PyPI** workflow in GitHub Actions.
   Run it from the release commit on `main`, entering the package version.
4. The workflow runs the runtime/scientific suites, builds the wheel and source
   archive, checks their metadata, runs the packaged tests against an installed
   wheel, and tests every extra independently on Linux and Windows. macOS is left
   out because a shortage of GitHub's machines blocked the 0.2.0 release twice;
   the ordinary checks still run there. Minimum declared dependency versions are tested on Python 3.10.
5. The workflow uploads to TestPyPI, compares both index file hashes with the
   built artifacts, and installs the TestPyPI wheel in a clean environment.
6. Only after that verification passes does it upload the same artifacts to
   PyPI. A final job verifies the PyPI hashes and performs a clean installation.

The workflow runs only when dispatched. Ordinary pushes do not publish a
package. Both publication jobs use named GitHub environments and Trusted
Publishing. Build artifacts are retained for 90 days. Commit time is supplied
as `SOURCE_DATE_EPOCH` to make archive timestamps reproducible.

If a version already exists, publication may skip its existing filenames,
but verification still requires their hashes to match exactly. A different
archive under the same version is a failure; fix the release and increment
the version rather than replacing an index file.

## Register the Julia package

Do this after the commit is on GitHub and its checks pass. The steps and rules
come from the [General registry](https://github.com/JuliaRegistries/General#registering-a-package-in-general)
and [Registrator](https://github.com/JuliaRegistries/Registrator.jl#how-to-use),
read on December 27, 2026.

1. Read `julia/src` by hand first. The registry accepts packages written with AI
   help only if a human maintainer fully understands the code. It asks authors to
   disclose substantial AI help in the README, and to answer reviewers in their own words.
2. Install the [Registrator app](https://github.com/apps/juliateam-registrator/installations/new)
   on the `huevat` repository (once).
3. Open the release commit on GitHub and add this comment:

   ```
   @JuliaRegistrator register subdir=julia
   ```

4. Registrator opens a pull request in the General registry and links to it. A new
   package merges by itself after 3 days if every check passes. A comment on that
   pull request stops the merge unless it contains `[noblock]`.
5. If a check fails, push a fix and comment on the new commit in the same way.
6. After the merge, TagBot (`.github/workflows/TagBot.yml`) tags the registered commit, as in
   `Huevat-v0.1.0`, and makes a GitHub release. It needs **Read and write permissions** under
   Settings > Actions > General > Workflow permissions. If no tag appears, run the TagBot
   workflow by hand in GitHub Actions.

   For the first registration, also change the install lines in `README.md` and `docs/JULIA.md` to
   `Pkg.add("Huevat")`.

From then on, don't force-push `main`: Julia installs the registered commit's files.
Later versions need a new `version` in `julia/Project.toml`, one step up without
skipping, and the same comment. They merge in about 15 minutes. `julia/LICENSE` must
stay a real copy of `LICENSE`, not a link.

## Local verification

```sh
uv sync --locked --all-extras
uv run --locked --all-extras pytest
uv run --locked --all-extras python tools/verify.py
uv build
uv run --locked twine check --strict dist/*
uv run --locked python tools/check_install.py --test-sdist
uv run --locked python tools/check_extras.py
```

For minimum-version tests, use Python 3.10:

```sh
uv run --locked --python 3.10 python tools/check_extras.py --minimum
```

After an upload, reproduce the index verification with:

```sh
uv run --locked python tools/check_index.py --repository testpypi --version 0.1.0
uv run --locked python tools/check_index.py --repository pypi --version 0.1.0
```

These commands require the exact uploaded archives in `dist/`.

## Installation

```sh
python -m pip install huevat
python -m pip install 'huevat[matplotlib]'
python -m pip install 'huevat[plotly]'
python -m pip install 'huevat[ultraplot]'
```

[PyPI Trusted Publishing](https://docs.pypi.org/publishing/publishing-to-pypi/)
and [pending publishers](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
document the account-side setup.
