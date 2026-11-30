# Architecture

Euclyd compiles a text program to a little-endian image and interprets that image. The compiler and the runtime share one reader and writer (`src/common/format.cpp`) so a byte the compiler emits is a byte the runtime accepts.

## Pipeline

1. `euclyd-compiler` parses `.model` text into symbols and ops.
2. With `--optimize`, it deletes identity ops, then dead ops, then unreferenced temps and constants. Inputs and outputs stay, because they are the model's ABI.
3. The image is written to a temporary file and renamed into place, so a failed compile does not leave a half-written golden.
4. `euclyd-run` (or `euclyd_load` / `euclyd_run` in the library) allocates one float buffer per symbol, copies inputs, executes ops in order, and copies outputs.

Images contain no timestamps, paths, or padding, so two compiles of the same source produce the same bytes.

## Text format

```
model <name>
input <name> <length>
output <name> <length>
temp <name> <length>
const <name> <float>...
add|sub|mul <dst> <src0> <src1>
relu|neg|sum <dst> <src>
```

`#` starts a comment. Names are identifiers. Lengths are in `float32` elements, from 1 to 4096. Sources must already be declared. A new destination becomes a temp whose length is inferred. `model` is required, and the program needs at least one output.

`add`, `sub`, and `mul` broadcast when one operand has length 1. `relu` and `neg` require equal lengths. `sum` reduces into `dst[0]` and writes zeros after that. In-place ops (`relu c c`) are legal. Constants cannot be destinations.

## Binary image

All integers are little-endian.

| Offset | Field |
| --- | --- |
| 0 | magic `ECLD` |
| 4 | version `u16` = 1 |
| 6 | flags `u16`, bit 0 = optimized |
| 8 | symbol count `u16` |
| 10 | op count `u16` |
| 12 | name length `u16` |
| 14 | reserved `u16` = 0 |
| 16 | model name bytes |

Each symbol is `kind u8`, `reserved u8 = 0`, `length u16`, `name length u16`, name bytes, and for constants `length` little-endian `f32` values. Kinds are 1 input, 2 output, 3 temp, 4 const.

Each op is 8 bytes: `opcode u8`, `arity u8`, `dst u16`, `src0 u16`, `src1 u16`. Opcodes are 1 add, 2 sub, 3 mul, 4 relu, 5 neg, 6 sum. Unary ops store `src1` as 0.

`euclyd-compiler --disassemble file.bin` prints the image as text. That is the review form for a golden-file update.

## Optimization

`--optimize` always sets the flag, even when nothing was removed.

Identity elimination deletes an op that writes a value back onto itself unchanged:

- `add x x 0` and `add x 0 x`
- `sub x x 0`
- `mul x x 1` and `mul x 1 x`

A constant counts when every element is that fill value, so a scalar `const zero 0` matches. Copies into a different name (`add dead a zero`) are not identities; dead-code elimination removes them when the destination is unused.

Dead-code elimination walks the block backward. An output's final value is live. A definition is kept when its destination is live, its sources become live, and the destination stops being live unless the op also reads it. Temps and constants that no remaining op uses are dropped and the indices are rewritten. The relative order of surviving ops does not change.

The pass does not fold constants into new symbols and does not prove that a `relu` is redundant.

## Runtime API

`include/euclyd/runtime.hpp` is a C API. `euclyd_load` reads an image, `euclyd_run` takes input pointers in declaration order and writes caller-allocated outputs, and `euclyd_free` releases the model. A null input pointer means zeros. The static library and the shared library export the same functions. `euclyd-run` links the static library so the driver is one file on Linux; on Windows the shared build still produces `euclyd_runtime.dll` beside the smoke-test executable.

## Python

`euclyd_sdk.compiler.compile_model` and `euclyd_sdk.runtime.run_model` call the executables. They do not reimplement the ISA. Header checks in Python read the 16-byte prefix only, which is enough for tests to assert the optimized flag and the symbol and op counts.

## Sample contract

`tests/regression/test_basic.model` is the byte-level contract for an unoptimized compile: 9 symbols, 5 ops, flag bit 0 clear. The optimized form of that same file is 5 symbols and 3 ops with the flag set. Both executions of `a = 1 2 3 4`, `b = 1 1 1 1` return `c = 3 5 7 9`.
