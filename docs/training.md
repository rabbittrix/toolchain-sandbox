# Training drills

This sandbox is the release surface of three software pieces. A production AI-compiler team would implement the compiler on LLVM and MLIR (custom dialects that lower network ops onto the chip). GCC can host a toolchain, but MLIR is the usual choice when the hardware is new. TCS does not contain LLVM. It gives you the same three artifacts to package, test, and ship, so the commands below are the ones to rehearse.

Say this in one sentence if asked what the three pieces are: the compiler, the runtime and its Python SDK, and the developer tools. Your job is to build, test, and distribute them reproducibly, not to write the compiler from scratch.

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

`.github/workflows/ci.yml` builds, then `pipeline_verify.py --stage build` checks that `tcs-compiler` exists. It packages with CPack, then `--stage package` checks that a `tcs-toolchain` archive is in `build/`. The same check runs on the practice screen after each command you type. A `v*` tag runs `.github/workflows/release.yml` (CPack, generated notes, GitHub release). A failed CI run triggers `.github/workflows/ai-triage.yml`.

```powershell
python ai-agents\triage_agent.py --self-test
python ai-agents\release_notes_generator.py
python ai-agents\test_case_generator.py --src src/compiler
```

Triage reads a CI log and returns a category, a suspected cause, and fixes. With no API key it stays on the local heuristic. Release notes are grouped from conventional commits. The test generator lists opcodes the tests do not cover yet.

## One pass, in order

Open the pipeline with `python screen/tcs_screen.py` and type these. Nothing runs until you press Enter. The AI stage judges the log and the artifact after every command. Build and package both have to be accepted.

```text
cmake -S src -B build
cmake --build build --config Release
cpack --config build/CPackConfig.cmake -G TGZ -C Release
```

Then the compiler checks, still typed into the same prompt:

1. `tcs-compiler tests/regression/test_basic.model -o screen/work/test_basic.bin --optimize --dump`
2. `tcs-run screen/work/test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1` and read `c = 3 5 7 9`.
3. `python tests/lit/run_lit.py`
4. `python tests/regression/run_regression.py`
5. `pytest -q`
