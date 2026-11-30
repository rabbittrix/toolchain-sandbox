# Training drills

This sandbox is the release and validation process for three software pieces. The compiler team writes the toolchain. Your job is to package it, prove it, and ship it.

Say this if asked what the compiler is built on: an AI-compiler stack for new inference hardware is usually LLVM-based, with MLIR dialects that lower the network onto the chip. GCC can host a toolchain too. MLIR is the usual choice when the hardware is new, because a custom dialect is easier to add than a new GCC backend.

TCS does not contain LLVM, GCC, or MLIR. Those stay with the compiler team. What is implemented here is the process around the three artifacts they hand you:

| Piece | In this tree | What you ship |
| --- | --- | --- |
| Compiler | `tcs-compiler` | The frontend binary. In production this is the LLVM/MLIR or GCC pipeline. |
| Runtime and SDK | `tcs_runtime` static and shared, plus `tcs_sdk` | Headers, libraries, and the Python package a user installs. |
| Developer tools | `tcs_cli.py` and the profiler | The commands a user types, including a wall-clock profile. |

The tools you are expected to know are the ones that move those three pieces: CMake and CPack (`.tar.gz`, `.deb`, `.rpm`), Docker, CTest, lit-style compiler tests, golden files, pytest, and a tag that becomes a GitHub release. The image format is deterministic so two builds of the same source produce the same bytes.

## 1. Compiler

The frontend. In production this is the MLIR pipeline from PyTorch or ONNX down to the chip. Here it is `tcs-compiler`.

```powershell
.\build\bin\Release\tcs-compiler.exe tests\regression\test_basic.model -o $env:TEMP\test_basic.bin --optimize --dump
```

```bash
tcs-compiler tests/regression/test_basic.model -o /tmp/test_basic.bin --optimize --dump
```

What to point at: the image is deterministic (no timestamps), `--optimize` is a flag in the header, and `--dump` is how you review a golden-file change before you accept it.

## 2. Runtime and SDK

The libraries a developer links, plus the Python bindings that call them.

```powershell
.\build\bin\Release\tcs-run.exe $env:TEMP\test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1
python -c "from tcs_sdk import compile_model, run_model; compile_model('tests/regression/test_basic.model', 'out.bin'); print(run_model('out.bin', {'a':[1,2,3,4],'b':[1,1,1,1]}).outputs)"
```

Expected result: `c = 3 5 7 9`, and the Python call prints `{'c': [3.0, 5.0, 7.0, 9.0]}`.

CMake installs both a static library and a shared library, plus `include/tcs/runtime.hpp` and a `TcsConfig.cmake` so another project can `find_package(Tcs)`.

## 3. Developer tools

The CLI a developer actually types, including a wall-clock profiler.

```powershell
python devtools\tcs_cli.py compile tests\regression\test_basic.model -o $env:TEMP\test_basic.bin --optimize
python devtools\tcs_cli.py run $env:TEMP\test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1
python devtools\tcs_cli.py profile tests\regression\test_basic.model --set a=1,2,3,4 --set b=1,1,1,1 --repeat 3
python devtools\tcs_cli.py test
```

## Regression

Compiler tests are file checks, not page clicks. Two runners are here on purpose:

- Golden bytes, the release contract: `python tests/regression/run_regression.py`
- Lit-style `RUN` / `CHECK` lines, which is how LLVM tests a compiler: `python tests/lit/run_lit.py`
- Python bindings: `pytest`

If a new compiler change breaks an old model, one of those three goes red. Regenerating a golden file is a conscious step (`--update`) followed by reading `tcs-compiler --disassemble`.

## Packaging

```powershell
cmake -S src -B build
cmake --build build --config Release
cmake --install build --prefix $env:TEMP\tcs --config Release
cpack --config build\CPackConfig.cmake -G TGZ -C Release
```

`bash packaging/scripts/package.sh` also builds `.deb`, and `.rpm` when `rpmbuild` is installed. Docker is the third package shape:

```bash
docker build -f packaging/Dockerfile --target runtime -t tcs-toolchain:runtime .
docker build -f packaging/Dockerfile --target dev -t tcs-toolchain:dev .
```

Reproducible means two builds of the same source produce the same image bytes. The `.bin` format has no dates or paths. Debug symbols stay in the separate compiler build; the image itself is the contract.

## CI and the AI-native loop

`.github/workflows/ci.yml` builds, validates, then packages. The AI check runs after the build, after validation, and after CPack. A `v*` tag runs `.github/workflows/release.yml`: the same validation, then CPack, then `create_release.py`, then a GitHub release that uploads the archives. A failed CI run triggers `.github/workflows/ai-triage.yml`.

```powershell
python ai-agents\triage_agent.py --self-test
python ai-agents\release_notes_generator.py
python ai-agents\test_case_generator.py --src src/compiler
```

Triage reads a CI log and returns a category, a suspected cause, and fixes. With no API key it stays on the local heuristic. Release notes are grouped from conventional commits. The test generator lists opcodes the tests do not cover yet.

## One pass, in order

Open the pipeline with `python screen/tcs_screen.py` and type these. Nothing runs until you press Enter. The AI stage judges the log and the artifact after every command. The release command refuses to run until validation and the package both exist.

```text
cmake -S src -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
python tests/lit/run_lit.py
python tests/regression/run_regression.py
pytest -q
cpack --config build/CPackConfig.cmake -G TGZ -C Release
python ai-agents/create_release.py --version v0.1.0
```

Validation stays partial until ctest, lit, golden regression, and pytest have all passed. The release bundle is `build/release/v0.1.0/` (notes, archive, manifest). Pushing a `v*` tag is what publishes that bundle on GitHub.

Compiler smoke, still typed into the same prompt:

1. `tcs-compiler tests/regression/test_basic.model -o screen/work/test_basic.bin --optimize --dump`
2. `tcs-run screen/work/test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1` and read `c = 3 5 7 9`.
