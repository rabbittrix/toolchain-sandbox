#include "parser.hpp"

#include <cctype>
#include <cmath>
#include <cstdlib>
#include <exception>
#include <filesystem>
#include <fstream>
#include <limits>
#include <sstream>
#include <unordered_map>

namespace euclyd {
namespace {

std::vector<std::string> tokenize(const std::string& line) {
    std::string stripped = line;
    const std::size_t hash = stripped.find('#');
    if (hash != std::string::npos) {
        stripped.resize(hash);
    }
    std::istringstream stream(stripped);
    std::vector<std::string> tokens;
    std::string token;
    while (stream >> token) {
        tokens.push_back(token);
    }
    return tokens;
}

bool is_ident(const std::string& name) {
    if (name.empty() || name.size() > kMaxName) {
        return false;
    }
    const unsigned char first = static_cast<unsigned char>(name[0]);
    if (!std::isalpha(first) && first != '_') {
        return false;
    }
    for (char ch : name) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (!std::isalnum(c) && c != '_') {
            return false;
        }
    }
    return true;
}

bool parse_length(const std::string& text, std::uint16_t& length, std::string& error) {
    if (text.empty() || text.size() > 5) {
        error = "invalid length '" + text + "'";
        return false;
    }
    for (char ch : text) {
        if (!std::isdigit(static_cast<unsigned char>(ch))) {
            error = "invalid length '" + text + "'";
            return false;
        }
    }
    try {
        const int value = std::stoi(text);
        if (value < 1 || value > static_cast<int>(kMaxLength)) {
            error = "length " + text + " is out of range 1.." + std::to_string(kMaxLength);
            return false;
        }
        length = static_cast<std::uint16_t>(value);
        return true;
    } catch (const std::exception&) {
        error = "invalid length '" + text + "'";
        return false;
    }
}

bool parse_f32(const std::string& text, float& value, std::string& error) {
    if (text.empty()) {
        error = "missing number";
        return false;
    }
    char* end = nullptr;
    const double parsed = std::strtod(text.c_str(), &end);
    if (end == text.c_str() || *end != '\0' || !std::isfinite(parsed)) {
        error = "invalid number '" + text + "'";
        return false;
    }
    if (parsed > static_cast<double>(std::numeric_limits<float>::max()) ||
        parsed < -static_cast<double>(std::numeric_limits<float>::max())) {
        error = "number '" + text + "' does not fit in float32";
        return false;
    }
    value = static_cast<float>(parsed);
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

class Assembler {
public:
    explicit Assembler(std::string filename) : filename_(std::move(filename)) {}

    Status finish(Module& module) {
        if (!saw_model_) {
            return error_at(0, "missing 'model <name>' directive");
        }
        module = std::move(module_);
        return validate(module);
    }

    Status line(int number, const std::string& text) {
        const std::vector<std::string> tokens = tokenize(text);
        if (tokens.empty()) {
            return Ok();
        }
        const std::string& keyword = tokens[0];
        if (keyword == "model") {
            return directive_model(number, tokens);
        }
        if (keyword == "input" || keyword == "output" || keyword == "temp") {
            return directive_tensor(number, tokens);
        }
        if (keyword == "const") {
            return directive_const(number, tokens);
        }
        Opcode opcode;
        if (!opcode_from_name(keyword, opcode)) {
            return error_at(number, "unknown opcode or directive '" + keyword + "'");
        }
        return directive_op(number, opcode, tokens);
    }

private:
    Status error_at(int number, const std::string& message) const {
        return Err(filename_ + ":" + std::to_string(number) + ": " + message);
    }

    Status add_symbol(int number, Symbol symbol) {
        if (!is_ident(symbol.name)) {
            return error_at(number, "invalid identifier '" + symbol.name + "'");
        }
        if (names_.count(symbol.name) != 0) {
            return error_at(number, "duplicate symbol '" + symbol.name + "'");
        }
        if (module_.symbols.size() >= kMaxSymbols) {
            return error_at(number, "too many symbols");
        }
        names_[symbol.name] = static_cast<std::uint16_t>(module_.symbols.size());
        module_.symbols.push_back(std::move(symbol));
        return Ok();
    }

    Status directive_model(int number, const std::vector<std::string>& tokens) {
        if (saw_model_) {
            return error_at(number, "model name already set");
        }
        if (tokens.size() != 2) {
            return error_at(number, "usage: model <name>");
        }
        if (!is_ident(tokens[1])) {
            return error_at(number, "invalid model name '" + tokens[1] + "'");
        }
        module_.name = tokens[1];
        saw_model_ = true;
        return Ok();
    }

    Status directive_tensor(int number, const std::vector<std::string>& tokens) {
        if (tokens.size() != 3) {
            return error_at(number, "usage: " + tokens[0] + " <name> <length>");
        }
        std::uint16_t length = 0;
        std::string why;
        if (!parse_length(tokens[2], length, why)) {
            return error_at(number, why);
        }
        Symbol symbol;
        symbol.name = tokens[1];
        symbol.length = length;
        if (tokens[0] == "input") {
            symbol.kind = SymbolKind::Input;
        } else if (tokens[0] == "output") {
            symbol.kind = SymbolKind::Output;
        } else {
            symbol.kind = SymbolKind::Temp;
        }
        return add_symbol(number, std::move(symbol));
    }

    Status directive_const(int number, const std::vector<std::string>& tokens) {
        if (tokens.size() < 3) {
            return error_at(number, "usage: const <name> <float>...");
        }
        Symbol symbol;
        symbol.name = tokens[1];
        symbol.kind = SymbolKind::Const;
        symbol.literal.reserve(tokens.size() - 2);
        for (std::size_t i = 2; i < tokens.size(); ++i) {
            float value = 0;
            std::string why;
            if (!parse_f32(tokens[i], value, why)) {
                return error_at(number, why);
            }
            symbol.literal.push_back(value);
        }
        if (symbol.literal.size() > kMaxLength) {
            return error_at(number, "const '" + symbol.name + "' is too long");
        }
        symbol.length = static_cast<std::uint16_t>(symbol.literal.size());
        return add_symbol(number, std::move(symbol));
    }

    Status lookup(int number, const std::string& name, std::uint16_t& index) const {
        const auto found = names_.find(name);
        if (found == names_.end()) {
            return error_at(number, "unknown symbol '" + name + "'");
        }
        index = found->second;
        return Ok();
    }

    Status ensure_dst(int number, const std::string& name, std::uint16_t length, bool flexible, std::uint16_t& index) {
        const auto found = names_.find(name);
        if (found == names_.end()) {
            Symbol symbol;
            symbol.name = name;
            symbol.kind = SymbolKind::Temp;
            symbol.length = length;
            Status status = add_symbol(number, std::move(symbol));
            if (!status.ok) {
                return status;
            }
            index = names_[name];
            return Ok();
        }
        index = found->second;
        const Symbol& symbol = module_.symbols[index];
        if (symbol.kind == SymbolKind::Const) {
            return error_at(number, "cannot write const '" + name + "'");
        }
        if (flexible) {
            if (symbol.length < 1) {
                return error_at(number, "destination '" + name + "' has no length");
            }
            return Ok();
        }
        if (symbol.length != length) {
            return error_at(number, "destination '" + name + "' has length " + std::to_string(symbol.length) +
                                        ", op produces " + std::to_string(length));
        }
        return Ok();
    }

    Status directive_op(int number, Opcode opcode, const std::vector<std::string>& tokens) {
        const int arity = opcode_arity(opcode);
        const std::size_t expected = static_cast<std::size_t>(arity) + 2;  // opcode dst src...
        if (tokens.size() != expected) {
            return error_at(number, std::string(opcode_name(opcode)) + " expects " + std::to_string(arity) +
                                        (arity == 1 ? " source" : " sources"));
        }
        if (module_.ops.size() >= kMaxOps) {
            return error_at(number, "too many ops");
        }
        std::uint16_t src0 = 0;
        std::uint16_t src1 = 0;
        Status status = lookup(number, tokens[2], src0);
        if (!status.ok) {
            return status;
        }
        if (arity == 2) {
            status = lookup(number, tokens[3], src1);
            if (!status.ok) {
                return status;
            }
        }
        const std::uint16_t left = module_.symbols[src0].length;
        std::uint16_t produced = left;
        if (opcode == Opcode::Sum) {
            produced = 1;
        } else if (arity == 2) {
            const std::uint16_t right = module_.symbols[src1].length;
            if (!broadcast_length(left, right, produced)) {
                return error_at(number, "cannot broadcast lengths " + std::to_string(left) + " and " +
                                            std::to_string(right));
            }
        }
        std::uint16_t dst = 0;
        status = ensure_dst(number, tokens[1], produced, opcode == Opcode::Sum, dst);
        if (!status.ok) {
            return status;
        }
        Op op;
        op.opcode = opcode;
        op.dst = dst;
        op.src0 = src0;
        op.src1 = src1;
        module_.ops.push_back(op);
        return Ok();
    }

    std::string filename_;
    Module module_;
    std::unordered_map<std::string, std::uint16_t> names_;
    bool saw_model_ = false;
};

}  // namespace

Status parse_model_text(const std::string& filename, const std::string& text, Module& module) {
    Assembler assembler(filename);
    std::string normalized = text;
    if (normalized.size() >= 3 && static_cast<unsigned char>(normalized[0]) == 0xef &&
        static_cast<unsigned char>(normalized[1]) == 0xbb && static_cast<unsigned char>(normalized[2]) == 0xbf) {
        normalized.erase(0, 3);
    }
    std::istringstream stream(normalized);
    std::string line;
    int number = 0;
    while (std::getline(stream, line)) {
        ++number;
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        Status status = assembler.line(number, line);
        if (!status.ok) {
            return status;
        }
    }
    return assembler.finish(module);
}

Status load_model_file(const std::string& path, Module& module) {
    const std::filesystem::path file(path);
    std::ifstream in(file);
    if (!in) {
        return Err(path + ":0: cannot open file");
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    return parse_model_text(path, buffer.str(), module);
}

}  // namespace euclyd
