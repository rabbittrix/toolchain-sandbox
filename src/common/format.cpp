#include "format.hpp"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <iomanip>
#include <sstream>
#include <utility>

namespace euclyd {
namespace {

bool host_little_endian() {
    const std::uint16_t value = 1;
    std::uint8_t first = 0;
    std::memcpy(&first, &value, 1);
    return first == 1;
}

void store_le_bytes(std::vector<std::uint8_t>& out, const unsigned char* bytes, std::size_t n) {
    if (host_little_endian()) {
        out.insert(out.end(), bytes, bytes + n);
        return;
    }
    out.insert(out.end(), bytes, bytes + n);
    std::reverse(out.end() - static_cast<std::ptrdiff_t>(n), out.end());
}

void append_u8(std::vector<std::uint8_t>& out, std::uint8_t value) { out.push_back(value); }

void append_u16(std::vector<std::uint8_t>& out, std::uint16_t value) {
    unsigned char bytes[2];
    bytes[0] = static_cast<unsigned char>(value & 0xffu);
    bytes[1] = static_cast<unsigned char>((value >> 8) & 0xffu);
    out.insert(out.end(), bytes, bytes + 2);
}

void append_f32(std::vector<std::uint8_t>& out, float value) {
    unsigned char bytes[4];
    std::memcpy(bytes, &value, 4);
    store_le_bytes(out, bytes, 4);
}

class Reader {
public:
    Reader(const std::uint8_t* data, std::size_t size) : data_(data), size_(size) {}

    bool u8(std::uint8_t& value) {
        if (pos_ + 1 > size_) {
            return false;
        }
        value = data_[pos_++];
        return true;
    }

    bool u16(std::uint16_t& value) {
        if (pos_ + 2 > size_) {
            return false;
        }
        value = static_cast<std::uint16_t>(data_[pos_] |
                                            (static_cast<std::uint16_t>(data_[pos_ + 1]) << 8));
        pos_ += 2;
        return true;
    }

    bool f32(float& value) {
        if (pos_ + 4 > size_) {
            return false;
        }
        unsigned char bytes[4];
        std::memcpy(bytes, data_ + pos_, 4);
        pos_ += 4;
        if (!host_little_endian()) {
            std::reverse(bytes, bytes + 4);
        }
        std::memcpy(&value, bytes, 4);
        return true;
    }

    bool bytes(std::size_t n, std::string& value) {
        if (pos_ + n > size_) {
            return false;
        }
        value.assign(reinterpret_cast<const char*>(data_ + pos_), n);
        pos_ += n;
        return true;
    }

    bool done() const { return pos_ == size_; }

private:
    const std::uint8_t* data_;
    std::size_t size_;
    std::size_t pos_ = 0;
};

bool is_ident(const std::string& name) {
    if (name.empty() || name.size() > kMaxName) {
        return false;
    }
    const unsigned char first = static_cast<unsigned char>(name[0]);
    if (!((first >= 'A' && first <= 'Z') || (first >= 'a' && first <= 'z') || first == '_')) {
        return false;
    }
    for (char ch : name) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (!((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_')) {
            return false;
        }
    }
    return true;
}

bool broadcast_length(std::uint16_t left, std::uint16_t right, std::uint16_t& out) {
    if (left == right || right == 1) {
        out = left;
        return true;
    }
    if (left == 1) {
        out = right;
        return true;
    }
    return false;
}

const char* kind_name(SymbolKind kind) {
    switch (kind) {
        case SymbolKind::Input:
            return "input";
        case SymbolKind::Output:
            return "output";
        case SymbolKind::Temp:
            return "temp";
        case SymbolKind::Const:
            return "const";
    }
    return "unknown";
}

std::string format_float(float value) {
    char buffer[64];
    std::snprintf(buffer, sizeof(buffer), "%.9g", static_cast<double>(value));
    return buffer;
}

}  // namespace

int opcode_arity(Opcode opcode) {
    switch (opcode) {
        case Opcode::Add:
        case Opcode::Sub:
        case Opcode::Mul:
            return 2;
        case Opcode::Relu:
        case Opcode::Neg:
        case Opcode::Sum:
            return 1;
    }
    return -1;
}

const char* opcode_name(Opcode opcode) {
    switch (opcode) {
        case Opcode::Add:
            return "add";
        case Opcode::Sub:
            return "sub";
        case Opcode::Mul:
            return "mul";
        case Opcode::Relu:
            return "relu";
        case Opcode::Neg:
            return "neg";
        case Opcode::Sum:
            return "sum";
    }
    return "unknown";
}

bool opcode_from_name(const std::string& name, Opcode& opcode) {
    if (name == "add") {
        opcode = Opcode::Add;
        return true;
    }
    if (name == "sub") {
        opcode = Opcode::Sub;
        return true;
    }
    if (name == "mul") {
        opcode = Opcode::Mul;
        return true;
    }
    if (name == "relu") {
        opcode = Opcode::Relu;
        return true;
    }
    if (name == "neg") {
        opcode = Opcode::Neg;
        return true;
    }
    if (name == "sum") {
        opcode = Opcode::Sum;
        return true;
    }
    return false;
}

Status validate(const Module& module) {
    if (!is_ident(module.name)) {
        return Err("model name must be an identifier");
    }
    if (module.symbols.size() > kMaxSymbols) {
        return Err("too many symbols");
    }
    if (module.ops.size() > kMaxOps) {
        return Err("too many ops");
    }
    bool saw_output = false;
    for (const Symbol& symbol : module.symbols) {
        if (!is_ident(symbol.name)) {
            return Err("invalid symbol name '" + symbol.name + "'");
        }
        if (symbol.length < 1 || symbol.length > kMaxLength) {
            return Err("symbol '" + symbol.name + "' length is out of range");
        }
        if (symbol.kind == SymbolKind::Const) {
            if (symbol.literal.size() != symbol.length) {
                return Err("const '" + symbol.name + "' length does not match its literal");
            }
        } else if (!symbol.literal.empty()) {
            return Err("symbol '" + symbol.name + "' carries a literal but is not const");
        }
        if (symbol.kind == SymbolKind::Output) {
            saw_output = true;
        }
    }
    if (!saw_output) {
        return Err("model has no outputs");
    }
    for (std::size_t i = 0; i < module.ops.size(); ++i) {
        const Op& op = module.ops[i];
        const int arity = opcode_arity(op.opcode);
        if (arity < 1) {
            return Err("op " + std::to_string(i) + " has an unknown opcode");
        }
        auto in_range = [&](std::uint16_t index) { return index < module.symbols.size(); };
        if (!in_range(op.dst) || !in_range(op.src0) || (arity == 2 && !in_range(op.src1))) {
            return Err("op " + std::to_string(i) + " references a missing symbol");
        }
        const Symbol& dst = module.symbols[op.dst];
        const Symbol& src0 = module.symbols[op.src0];
        if (dst.kind == SymbolKind::Const) {
            return Err("op " + std::to_string(i) + " writes const '" + dst.name + "'");
        }
        if (arity == 1) {
            if (op.opcode == Opcode::Sum) {
                if (dst.length < 1) {
                    return Err("sum '" + dst.name + "' needs a destination");
                }
            } else if (dst.length != src0.length) {
                return Err(std::string(opcode_name(op.opcode)) + " '" + dst.name + "' and '" + src0.name +
                           "' lengths differ");
            }
            continue;
        }
        const Symbol& src1 = module.symbols[op.src1];
        std::uint16_t result = 0;
        if (!broadcast_length(src0.length, src1.length, result) || result != dst.length) {
            return Err(std::string(opcode_name(op.opcode)) + " cannot broadcast '" + src0.name + "' and '" +
                       src1.name + "' into '" + dst.name + "'");
        }
    }
    return Ok();
}

Status write_binary(const Module& module, std::ostream& out) {
    Status status = validate(module);
    if (!status.ok) {
        return status;
    }
    if (module.name.size() > kMaxName) {
        return Err("model name is too long");
    }
    std::vector<std::uint8_t> buffer;
    buffer.reserve(256 + module.ops.size() * 8);
    append_u8(buffer, static_cast<std::uint8_t>(kMagic[0]));
    append_u8(buffer, static_cast<std::uint8_t>(kMagic[1]));
    append_u8(buffer, static_cast<std::uint8_t>(kMagic[2]));
    append_u8(buffer, static_cast<std::uint8_t>(kMagic[3]));
    append_u16(buffer, kFormatVersion);
    append_u16(buffer, module.flags);
    append_u16(buffer, static_cast<std::uint16_t>(module.symbols.size()));
    append_u16(buffer, static_cast<std::uint16_t>(module.ops.size()));
    append_u16(buffer, static_cast<std::uint16_t>(module.name.size()));
    append_u16(buffer, 0);
    buffer.insert(buffer.end(), module.name.begin(), module.name.end());
    for (const Symbol& symbol : module.symbols) {
        append_u8(buffer, static_cast<std::uint8_t>(symbol.kind));
        append_u8(buffer, 0);
        append_u16(buffer, symbol.length);
        append_u16(buffer, static_cast<std::uint16_t>(symbol.name.size()));
        buffer.insert(buffer.end(), symbol.name.begin(), symbol.name.end());
        if (symbol.kind == SymbolKind::Const) {
            for (float value : symbol.literal) {
                append_f32(buffer, value);
            }
        }
    }
    for (const Op& op : module.ops) {
        const int arity = opcode_arity(op.opcode);
        append_u8(buffer, static_cast<std::uint8_t>(op.opcode));
        append_u8(buffer, static_cast<std::uint8_t>(arity));
        append_u16(buffer, op.dst);
        append_u16(buffer, op.src0);
        append_u16(buffer, arity == 2 ? op.src1 : 0);
    }
    out.write(reinterpret_cast<const char*>(buffer.data()), static_cast<std::streamsize>(buffer.size()));
    if (!out) {
        return Err("failed to write binary image");
    }
    return Ok();
}

Status read_binary(std::istream& in, Module& module) {
    module = Module{};
    in.seekg(0, std::ios::end);
    const std::streamoff end = in.tellg();
    if (end < 0) {
        return Err("cannot size binary image");
    }
    if (static_cast<unsigned long long>(end) > kMaxFileBytes) {
        return Err("binary image is too large");
    }
    in.seekg(0, std::ios::beg);
    std::vector<std::uint8_t> buffer(static_cast<std::size_t>(end));
    if (end > 0) {
        in.read(reinterpret_cast<char*>(buffer.data()), end);
        if (in.gcount() != static_cast<std::streamsize>(end)) {
            return Err("failed to read binary image");
        }
    }
    Reader reader(buffer.data(), buffer.size());
    std::uint8_t magic[4] = {};
    for (std::uint8_t& byte : magic) {
        if (!reader.u8(byte)) {
            return Err("truncated header");
        }
    }
    if (std::memcmp(magic, kMagic, 4) != 0) {
        return Err("bad magic (expected ECLD)");
    }
    std::uint16_t version = 0;
    std::uint16_t flags = 0;
    std::uint16_t symbol_count = 0;
    std::uint16_t op_count = 0;
    std::uint16_t name_len = 0;
    std::uint16_t reserved = 0;
    if (!reader.u16(version) || !reader.u16(flags) || !reader.u16(symbol_count) || !reader.u16(op_count) ||
        !reader.u16(name_len) || !reader.u16(reserved)) {
        return Err("truncated header");
    }
    if (version != kFormatVersion) {
        return Err("unsupported binary version " + std::to_string(version));
    }
    if (reserved != 0) {
        return Err("reserved header field is not zero");
    }
    if (name_len > kMaxName || !reader.bytes(name_len, module.name)) {
        return Err("truncated model name");
    }
    module.flags = flags;
    module.symbols.reserve(symbol_count);
    for (std::uint16_t i = 0; i < symbol_count; ++i) {
        std::uint8_t kind_raw = 0;
        std::uint8_t sym_reserved = 0;
        std::uint16_t length = 0;
        std::uint16_t sym_name_len = 0;
        if (!reader.u8(kind_raw) || !reader.u8(sym_reserved) || !reader.u16(length) || !reader.u16(sym_name_len)) {
            return Err("truncated symbol");
        }
        if (sym_reserved != 0) {
            return Err("symbol reserved field is not zero");
        }
        Symbol symbol;
        if (sym_name_len > kMaxName || !reader.bytes(sym_name_len, symbol.name)) {
            return Err("truncated symbol name");
        }
        switch (kind_raw) {
            case 1:
                symbol.kind = SymbolKind::Input;
                break;
            case 2:
                symbol.kind = SymbolKind::Output;
                break;
            case 3:
                symbol.kind = SymbolKind::Temp;
                break;
            case 4:
                symbol.kind = SymbolKind::Const;
                break;
            default:
                return Err("unknown symbol kind");
        }
        symbol.length = length;
        if (symbol.kind == SymbolKind::Const) {
            symbol.literal.resize(length);
            for (std::uint16_t n = 0; n < length; ++n) {
                if (!reader.f32(symbol.literal[n])) {
                    return Err("truncated const literal");
                }
            }
        }
        module.symbols.push_back(std::move(symbol));
    }
    module.ops.reserve(op_count);
    for (std::uint16_t i = 0; i < op_count; ++i) {
        std::uint8_t opcode_raw = 0;
        std::uint8_t arity = 0;
        Op op;
        if (!reader.u8(opcode_raw) || !reader.u8(arity) || !reader.u16(op.dst) || !reader.u16(op.src0) ||
            !reader.u16(op.src1)) {
            return Err("truncated op");
        }
        switch (opcode_raw) {
            case 1:
                op.opcode = Opcode::Add;
                break;
            case 2:
                op.opcode = Opcode::Sub;
                break;
            case 3:
                op.opcode = Opcode::Mul;
                break;
            case 4:
                op.opcode = Opcode::Relu;
                break;
            case 5:
                op.opcode = Opcode::Neg;
                break;
            case 6:
                op.opcode = Opcode::Sum;
                break;
            default:
                return Err("unknown opcode " + std::to_string(opcode_raw));
        }
        if (arity != static_cast<std::uint8_t>(opcode_arity(op.opcode))) {
            return Err("op arity does not match opcode");
        }
        if (arity == 1) {
            op.src1 = 0;
        }
        module.ops.push_back(op);
    }
    if (!reader.done()) {
        return Err("trailing bytes after binary image");
    }
    Status status = validate(module);
    if (!status.ok) {
        return status;
    }
    return Ok();
}

std::string disassemble(const Module& module) {
    std::ostringstream out;
    out << "; euclyd bin v" << kFormatVersion << "\n";
    out << "model " << module.name << "\n";
    out << "flags 0x" << std::hex << std::setw(4) << std::setfill('0') << module.flags << std::dec
        << std::setfill(' ') << "\n";
    out << "symbols " << module.symbols.size() << "\n";
    out << "ops " << module.ops.size() << "\n";
    for (std::size_t i = 0; i < module.symbols.size(); ++i) {
        const Symbol& symbol = module.symbols[i];
        out << "symbol " << i << " " << kind_name(symbol.kind) << " " << symbol.name << " " << symbol.length;
        if (symbol.kind == SymbolKind::Const) {
            for (float value : symbol.literal) {
                out << " " << format_float(value);
            }
        }
        out << "\n";
    }
    for (const Op& op : module.ops) {
        out << "op " << opcode_name(op.opcode) << " " << module.symbols[op.dst].name << " "
            << module.symbols[op.src0].name;
        if (opcode_arity(op.opcode) == 2) {
            out << " " << module.symbols[op.src1].name;
        }
        out << "\n";
    }
    return out.str();
}

}  // namespace euclyd
