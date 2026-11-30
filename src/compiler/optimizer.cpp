#include "optimizer.hpp"

#include <utility>
#include <vector>

namespace euclyd {
namespace {

bool filled_with(const Module& module, std::uint16_t index, float value) {
    if (index >= module.symbols.size()) {
        return false;
    }
    const Symbol& symbol = module.symbols[index];
    if (symbol.kind != SymbolKind::Const || symbol.literal.empty()) {
        return false;
    }
    for (float item : symbol.literal) {
        if (item != value) {
            return false;
        }
    }
    return true;
}

bool is_identity(const Module& module, const Op& op) {
    switch (op.opcode) {
        case Opcode::Add:
            return (op.src0 == op.dst && filled_with(module, op.src1, 0.f)) ||
                   (op.src1 == op.dst && filled_with(module, op.src0, 0.f));
        case Opcode::Sub:
            return op.src0 == op.dst && filled_with(module, op.src1, 0.f);
        case Opcode::Mul:
            return (op.src0 == op.dst && filled_with(module, op.src1, 1.f)) ||
                   (op.src1 == op.dst && filled_with(module, op.src0, 1.f));
        case Opcode::Relu:
        case Opcode::Neg:
        case Opcode::Sum:
            return false;
    }
    return false;
}

}  // namespace

OptStats optimize(Module& module) {
    OptStats stats;
    std::vector<Op> without_identity;
    without_identity.reserve(module.ops.size());
    for (const Op& op : module.ops) {
        if (is_identity(module, op)) {
            ++stats.removed_identity;
            continue;
        }
        without_identity.push_back(op);
    }
    module.ops.swap(without_identity);

    std::vector<char> needed(module.symbols.size(), 0);
    for (std::size_t i = 0; i < module.symbols.size(); ++i) {
        if (module.symbols[i].kind == SymbolKind::Output) {
            needed[i] = 1;
        }
    }
    std::vector<char> keep(module.ops.size(), 0);
    for (std::size_t n = module.ops.size(); n > 0; --n) {
        const std::size_t index = n - 1;
        const Op& op = module.ops[index];
        if (!needed[op.dst]) {
            ++stats.removed_dead;
            continue;
        }
        keep[index] = 1;
        needed[op.src0] = 1;
        const bool binary = opcode_arity(op.opcode) == 2;
        if (binary) {
            needed[op.src1] = 1;
        }
        const bool reads_dst = op.src0 == op.dst || (binary && op.src1 == op.dst);
        if (!reads_dst) {
            needed[op.dst] = 0;
        }
    }
    std::vector<Op> live;
    live.reserve(module.ops.size());
    for (std::size_t i = 0; i < module.ops.size(); ++i) {
        if (keep[i]) {
            live.push_back(module.ops[i]);
        }
    }
    module.ops.swap(live);

    std::vector<char> used(module.symbols.size(), 0);
    for (std::size_t i = 0; i < module.symbols.size(); ++i) {
        const SymbolKind kind = module.symbols[i].kind;
        if (kind == SymbolKind::Input || kind == SymbolKind::Output) {
            used[i] = 1;
        }
    }
    for (const Op& op : module.ops) {
        used[op.dst] = 1;
        used[op.src0] = 1;
        if (opcode_arity(op.opcode) == 2) {
            used[op.src1] = 1;
        }
    }
    std::vector<std::uint16_t> remap(module.symbols.size(), 0);
    std::vector<Symbol> kept_symbols;
    kept_symbols.reserve(module.symbols.size());
    for (std::size_t i = 0; i < module.symbols.size(); ++i) {
        if (!used[i]) {
            ++stats.removed_symbols;
            continue;
        }
        remap[i] = static_cast<std::uint16_t>(kept_symbols.size());
        kept_symbols.push_back(std::move(module.symbols[i]));
    }
    module.symbols.swap(kept_symbols);
    for (Op& op : module.ops) {
        op.dst = remap[op.dst];
        op.src0 = remap[op.src0];
        if (opcode_arity(op.opcode) == 2) {
            op.src1 = remap[op.src1];
        } else {
            op.src1 = 0;
        }
    }
    module.flags = static_cast<std::uint16_t>(module.flags | kFlagOptimized);
    return stats;
}

}  // namespace euclyd
