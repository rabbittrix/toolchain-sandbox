# Getting started

This walkthrough builds the toolchain, installs the Python SDK, and runs the sample model. Use Linux or WSL for the bash steps. Use PowerShell on Windows if you are not in WSL.

## 1. Install host tools

Linux / WSL:

```bash
sudo apt-get update
sudo apt-get install -y build-essential cmake python3 python3-venv python3-pip
```

Windows: install Visual Studio 2022 with the Desktop development with C++ workload, CMake, and Python 3.10 or newer. You do not need to launch the Developer Prompt; CMake finds the Visual Studio generator by itself.

## 2. Build

Linux / WSL, from the repository root:

```bash
bash packaging/scripts/build.sh
```

Windows PowerShell:

```powershell
cmake -S src -B build
cmake --build build --config Release
```

The compiler and runner are `build/bin/euclyd-compiler` on single-config generators and `build/bin/Release/euclyd-compiler.exe` with Visual Studio.

## 3. Install the SDK

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e sdk -r sdk/requirements.txt
```

PowerShell uses `.\.venv\Scripts\Activate.ps1` and `python -m venv .venv`.

## 4. Compile and run the sample

```bash
euclyd-compiler tests/regression/test_basic.model -o /tmp/test_basic.bin
euclyd-run /tmp/test_basic.bin --set a=1,2,3,4 --set b=1,1,1,1
```

Expected text:

```
c = 3 5 7 9
```

`--optimize` drops the dead copies in that model. The numbers stay the same. `--dump` prints a disassembly to stdout while writing the image.

## 5. Run the suites

```bash
ctest --test-dir build --output-on-failure
pytest
python devtools/euclyd_cli.py test
```

On a Visual Studio build, add `-C Release` to `ctest`.

## 6. Optional: a clean install prefix

```bash
cmake --install build --prefix "$HOME/euclyd" --config Release
export EUCLYD_HOME="$HOME/euclyd"
export PATH="$EUCLYD_HOME/bin:$PATH"
```

The SDK looks at `EUCLYD_HOME/bin` before the build tree.

Next: [architecture.md](architecture.md) for the file format, then [release-process.md](release-process.md) for packages and tags.
