#pragma once

#include <cstdint>
#include <iosfwd>
#include <string>
#include <vector>

// On-disk model image, little-endian, version 1.
//
//   [0:4]   magic "ECLD"
//   [4:6]   version u16          (1)
//   [6:8]   flags u16            (bit 0 = optimized)
//   [8:10]  symbol_count u16
//   [10:12] op_count u16
//   [12:14] name_length u16
//   [14:16] reserved u16         (must be 0)
//   [16:16+name_length] model name, no trailing NUL
//   symbols, in order:
//     kind u8                    (1 input, 2 output, 3 temp, 4 const)
//     reserved u8                (must be 0)
//     length u16
//     name_length u16
//     name bytes
//     if const: length × f32
//   ops, in order, 8 bytes each:
//     opcode u8                  (1 add, 2 sub, 3 mul, 4 relu, 5 neg, 6 sum)
//     arity u8                   (1 or 2)
//     dst u16
//     src0 u16
//     src1 u16                   (0 when arity is 1)
//
// Elementwise add/sub/mul broadcast a length-1 operand. sum writes the
// reduction to dst[0] and zeros the rest. Lengths are float32 elements.

namespace euclyd {

constexpr std::uint16_t kFormatVersion = 1;
constexpr std::uint16_t kFlagOptimized = 0x1;
constexpr char kMagic[4] = {'E', 'C', 'L', 'D'};
constexpr std::size_t kMaxSymbols = 65535;
constexpr std::size_t kMaxOps = 65535;
constexpr std::uint16_t kMaxLength = 4096;
constexpr std::size_t kMaxName = 256;
constexpr std::size_t kMaxFileBytes = 8u * 1024u * 1024u;

enum class SymbolKind : std::uint8_t {
    Input = 1,
    Output = 2,
    Temp = 3,
    Const = 4
};

enum class Opcode : std::uint8_t {
    Add = 1,
    Sub = 2,
    Mul = 3,
    Relu = 4,
    Neg = 5,
    Sum = 6
};

struct Symbol {
    std::string name;
    SymbolKind kind = SymbolKind::Temp;
    std::uint16_t length = 0;
    std::vector<float> literal;
};

struct Op {
    Opcode opcode = Opcode::Add;
    std::uint16_t dst = 0;
    std::uint16_t src0 = 0;
    std::uint16_t src1 = 0;
};

struct Module {
    std::string name;
    std::uint16_t flags = 0;
    std::vector<Symbol> symbols;
    std::vector<Op> ops;
};

struct Status {
    bool ok = true;
    std::string message;
};

inline Status Ok() { return Status{}; }

inline Status Err(std::string message) {
    Status status;
    status.ok = false;
    status.message = std::move(message);
    return status;
}

int opcode_arity(Opcode opcode);
const char* opcode_name(Opcode opcode);
bool opcode_from_name(const std::string& name, Opcode& opcode);

Status validate(const Module& module);
Status write_binary(const Module& module, std::ostream& out);
Status read_binary(std::istream& in, Module& module);
std::string disassemble(const Module& module);

}  // namespace euclyd
