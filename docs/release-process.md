# Release process

Releases are git tags. The sandbox version in `src/CMakeLists.txt` (`project(... VERSION 0.1.0)`) and `sdk/pyproject.toml` should move together before the tag.

## Day to day

Every push and pull request runs `.github/workflows/ci.yml` on Ubuntu:

1. `bash packaging/scripts/build.sh`
2. CTest (round-trip, shared library, golden regression)
3. `black --check` and `flake8`
4. `pytest`
5. A smoke call of each AI agent

A failing CI run on the default branch triggers `.github/workflows/ai-triage.yml`, which comments with a diagnosis. `workflow_run` only fires from the workflow file on the default branch.

## Cutting a release

```bash
# from a clean tree whose tests passed
git tag v0.1.0
git push origin v0.1.0
```

`.github/workflows/release.yml` then:

1. Configures and builds the Release tree.
2. Runs CPack for `TGZ` and `DEB`, and `RPM` when `rpmbuild` is installed.
3. Runs `ai-agents/release_notes_generator.py` from the previous tag to `HEAD`.
4. Creates a GitHub Release and uploads the archives.

Conventional commit subjects are grouped into Breaking changes, Features, Fixes, Performance, Documentation, Tests, Internal, and Other. A subject that ends in `!`, or a body that contains `BREAKING CHANGE`, lands in Breaking changes.

## Packaging locally

```bash
bash packaging/scripts/package.sh
```

The script builds first, then `cpack -G "TGZ;DEB"` and adds `RPM` only if `rpmbuild` exists. Multi-config generators (Visual Studio) get `-C Release`.

The Debian maintainer field and the package name `euclyd-toolchain` are set in `src/CMakeLists.txt`. Archives are named `euclyd-toolchain-<version>-<system>`.

Install a tarball somewhere and point the SDK at it:

```bash
tar -C "$HOME/euclyd" -xzf build/euclyd-toolchain-*.tar.gz
export EUCLYD_HOME="$HOME/euclyd"
```

The exact prefix inside the archive follows CPack's default (`/usr` on the DEB, and the install prefix layout for the tarball). `cmake --install build --prefix <dest>` is the direct way to see the layout without CPack.

## Golden files

`tests/regression/*.expected` are compiler outputs, stored as bytes. They are part of the release contract: a change in padding, symbol order, or opcode numbering is a breaking image change even when runtime results stay the same.

To regenerate after an intentional format change:

```bash
python tests/regression/run_regression.py --update
euclyd-compiler --disassemble tests/regression/test_basic.expected
```

Commit the new `.expected` file in the same change as the compiler. The integration tests still check optimized and unoptimized execution against known tensors, so a golden update that silently changes results fails pytest.

## Docker images

The runtime image is the artifact a validation lab would boot. The dev image is what an engineer uses to rebuild.

```bash
docker build -f packaging/Dockerfile --target runtime -t euclyd-toolchain:runtime .
docker build -f packaging/Dockerfile --target dev -t euclyd-toolchain:dev .
```

`packaging/Dockerfile.dev` is the single-stage alternative. Compose builds both targets:

```bash
docker compose -f packaging/docker-compose.yml build
```

## Failure triage

When CI fails, download the log (or let the triage workflow do it) and run:

```bash
python ai-agents/triage_agent.py --log failure.log --format markdown
```

Fix the first diagnostic the report quotes, push, and let CI run again. Do not regenerate goldens to make a red test green unless the disassembly change is the intended release.
