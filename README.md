# toolchain-sandbox

Training sandbox for a Release & Validation Engineer working on an AI compiler toolchain. TCS is a fictional semiconductor-AI stack: a small compiler turns a text model into a deterministic binary image, and a runtime executes that image. Nothing here talks to a real accelerator. The point is the engineering around the compiler: reproducible builds, golden outputs, packages, CI, and the agents that read failures.

## Architecture

```mermaid
flowchart LR
    model[".model text"] --> compiler["tcs-compiler"]
    compiler --> image[".bin image"]
    image --> runtime["libtcs_runtime / tcs-run"]
    runtime --> tensors["output tensors"]
    sdk["tcs_sdk"] --> compiler
    sdk --> runtime
    cli["tcs CLI"] --> sdk
    ci["GitHub Actions"] --> agents["triage, notes, test ideas"]
```

| Piece | What it does |
| --- | --- |
| `src/compiler` | Parses `.model` text, optionally optimizes, writes a `TCSD` image |
| `src/runtime` | Static and shared libraries, plus the `tcs-run` driver |
| `sdk/tcs_sdk` | Python wrappers that shell out to those binaries |
| `devtools` | `compile`, `run`, `profile`, and `test` commands |
| `tests/regression` | Byte-for-byte comparison against `test_basic.expected` |
| `ai-agents` | Failure triage, release notes, and missing-test suggestions |
| `packaging` | CPack packages, Docker images, and build scripts |

The image format, the instruction set, and the two optimization passes are specified in [docs/architecture.md](docs/architecture.md).

## Layout

```text
toolchain-sandbox/
  src/            CMake project (compiler, runtime, install, CPack)
  sdk/            pip-installable tcs-sdk
  devtools/       click CLI and profiler
  tests/          regression goldens and integration tests
  ai-agents/      triage, release notes, test-case generator
  packaging/      Dockerfiles, compose, shell scripts
  .github/        CI, release, and AI triage workflows
  docs/           longer guides
```

## Practice screen

The screen is the release pipeline. You type build, then validation, then package, then the release command. After each one, the AI stage reads that log and checks the artifact. The pipeline is accepted only when all four stages are.

```powershell
.\.venv\Scripts\Activate.ps1
python screen\tcs_screen.py
```

It opens at <http://127.0.0.1:8765>. The commands to type are in [docs/training.md](docs/training.md).

## Quick start

Both paths end with the same check: compile the sample model, run it, and see `c = 3 5 7 9`.

### Linux or WSL

```bash
sudo apt-get update
sudo apt-get install -y build-essential cmake python3 python3-venv python3-pip
bash packaging/scripts/build.sh
python3 -m venv .venv
source .venv/bin/activate
pip install -e sdk -r sdk/requirements.txt
export PATH="$PWD/build/bin:$PATH"
tcs-compiler tests/regression/test_basic.model -o /tmp/test_basic.bin --optimize
tcs-run /tmp/test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1
python devtools/tcs_cli.py test
```

Inside WSL, clone or copy the tree onto the Linux filesystem (`~/src`), not under `/mnt/c`. Builds on the Windows mount are much slower.

### Windows PowerShell

CMake's Visual Studio generator finds the compiler even when `cl` is not on `PATH`. Install [Visual Studio 2022 Build Tools](https://visualstudio.microsoft.com/downloads/) with the C++ workload, plus CMake and Python 3.10+.

```powershell
cmake -S src -B build
cmake --build build --config Release
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e sdk -r sdk/requirements.txt
.\build\bin\Release\tcs-compiler.exe tests\regression\test_basic.model -o $env:TEMP\test_basic.bin
.\build\bin\Release\tcs-run.exe $env:TEMP\test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1
python devtools\tcs_cli.py test
```

If you use the Ninja or NMake generator, the executables land in `build\bin\` with no `Release` directory. `tcs_sdk.utils.find_tool` checks both.

## Build

The CMake root is `src/CMakeLists.txt`. It builds:

- `tcs-compiler` — `tcs-compiler input.model -o output.bin --optimize`
- `tcs_runtime` — static library
- `tcs_runtime` shared library (`tcs_runtime.dll` / `libtcs_runtime.so`)
- `tcs-run` — command-line loader linked to the static runtime

```bash
cmake -S src -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
cmake --install build --prefix /tmp/tcs --config Release
```

`--config Release` is required for Visual Studio and ignored by single-config generators. Installed layout:

```text
bin/tcs-compiler
bin/tcs-run
bin/tcs_runtime.dll          # Windows only
lib/libtcs_runtime.a
lib/libtcs_runtime.so
include/tcs/runtime.hpp
lib/cmake/TCS/TcsConfig.cmake
```

Downstream CMake projects can `find_package(TCS)` and link `tcs::tcs_runtime`.

## Test

```bash
ctest --test-dir build --output-on-failure          # Linux
ctest --test-dir build -C Release --output-on-failure  # Visual Studio
pytest
```

`bash packaging/scripts/test.sh` does the build, CTest, and pytest. CTest runs a format round-trip, a shared-library smoke check, and the golden regression. Pytest covers the SDK, the CLI, the full pipeline, and the agents' offline behavior.

The golden file `tests/regression/test_basic.expected` is the unoptimized image. After an intentional compiler change:

```bash
python tests/regression/run_regression.py --update
tcs-compiler --disassemble tests/regression/test_basic.expected
```

Review the disassembly before keeping the new bytes. Optimized images are not golden files; tests check that they set the optimized flag, shrink this sample, and still return the same tensors.

## Packaging

CPack is configured in `src/CMakeLists.txt` for a `.tar.gz`, a `.deb`, and a `.rpm` when `rpmbuild` is installed.

```bash
bash packaging/scripts/package.sh
# archives appear in build/
```

Docker, from the repository root:

```bash
docker build -f packaging/Dockerfile --target runtime -t tcs-toolchain:runtime .
docker build -f packaging/Dockerfile --target dev -t tcs-toolchain:dev .
docker compose -f packaging/docker-compose.yml build
```

`packaging/Dockerfile` is three stages: compile, a minimal runtime image whose entrypoint is `tcs-compiler`, and a dev image with Python. `packaging/Dockerfile.dev` is a single-stage image that keeps the build tree.

Every push runs `.github/workflows/release.yml`, which builds the packages, writes release notes, and publishes a GitHub release named `v0.1.0-<commit>`. Details are in [docs/release-process.md](docs/release-process.md).

## SDK and CLI

```bash
pip install -e sdk -r sdk/requirements.txt
```

```python
from tcs_sdk import compile_model, run_model

compile_model("tests/regression/test_basic.model", "out.bin", optimize=True)
print(run_model("out.bin", {"a": [1, 2, 3, 4], "b": [1, 1, 1, 1]}).outputs)
```

```bash
python devtools/tcs_cli.py compile model.model -o model.bin --optimize
python devtools/tcs_cli.py run model.bin --set a=1,2,3,4 --json
python devtools/tcs_cli.py profile model.model --set a=1,2,3,4 --repeat 5
python devtools/tcs_cli.py test
```

The profiler reports wall-clock time, including process startup. It is a host measurement, not a device counter.

`TCS_HOME` (an install prefix), `TCS_COMPILER`, and `TCS_RUN` override tool lookup.

## AI agents

```bash
python ai-agents/triage_agent.py --log failure.log --format markdown
python ai-agents/release_notes_generator.py --version v0.1.0
python ai-agents/test_case_generator.py --src src/compiler
```

With no API key, triage uses a local heuristic and still returns a category, a suspected cause, and fixes. `OPENAI_API_KEY` or `OLLAMA_HOST` plus `--engine auto` sends a redacted log to that model. The CI failure workflow is `.github/workflows/ai-triage.yml`. See [docs/ai-agents.md](docs/ai-agents.md).

## A one-file model

```text
model scale
input x 4
output y 4
const two 2
mul y x two
relu y y
```

Declare `model`, inputs, outputs, and constants before the ops that read them. A destination that has not been declared becomes a temporary. `add`, `sub`, and `mul` broadcast a length-1 operand. `relu` and `neg` need equal lengths. `sum` writes the total into the first element and zeros the rest.

## Troubleshooting

**`tcs-compiler` is not found.** Build first, or set `TCS_COMPILER` to the executable. Pytest skips toolchain tests when the binary is absent; the agent tests still run.

**`cl` is not recognized.** Use the Visual Studio generator (`cmake -S src -B build`) from a normal prompt, or open the Developer PowerShell so `cl` is on `PATH`. CMake 3.16+ locates VS 2022 on its own.

**`pip install` says the environment is externally managed.** Create the `.venv` shown above and install into that. Do not use `--break-system-packages` on a machine you care about.

**CPack RPM failed.** Install `rpm` / `rpmbuild`, or package `TGZ` and `DEB` only. `package.sh` adds RPM only when `rpmbuild` is on `PATH`.

**Regression bytes differ.** Run `tcs-compiler --disassemble` on both images. If the change is intended, regenerate with `python tests/regression/run_regression.py --update` and review the diff.

**Docker build cannot find `README.md` or the golden image.** Run the commands from the repository root so the build context is the whole tree, and generate `tests/regression/test_basic.expected` before packaging.

**AI triage did not comment.** `workflow_run` jobs are taken from the default branch, and GitHub often hides pull-request numbers on runs that came from forks. The workflow falls back to a commit comment.

**Shell scripts fail with `$'\r'`.** The repo forces `.sh` files to LF via `.gitattributes`. Re-checkout if a Windows tool rewrote them.
