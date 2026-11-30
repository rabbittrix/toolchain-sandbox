#include "optimizer.hpp"
#include "parser.hpp"
#include "version.hpp"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace {

const char* kUsage =
    "euclyd-compiler — compile a Euclyd .model file to a .bin image\n"
    "\n"
    "Usage:\n"
    "  euclyd-compiler <input.model> -o <output.bin> [--optimize] [--dump] [--verbose]\n"
    "  euclyd-compiler --disassemble <file.bin>\n"
    "  euclyd-compiler --version\n"
    "  euclyd-compiler --help\n"
    "\n"
    "  --optimize, -O   Run identity elimination and dead-code elimination\n"
    "  --dump           Print the image disassembly to stdout\n"
    "  --verbose, -v    Print optimization stats on stderr\n";

[[noreturn]] void die(const std::string& message) {
    std::cerr << "euclyd-compiler: " << message << "\n";
    std::exit(1);
}

bool write_file(const std::filesystem::path& output, const euclyd::Module& module, std::string& error) {
    const std::filesystem::path parent = output.parent_path();
    if (!parent.empty()) {
        std::error_code ec;
        std::filesystem::create_directories(parent, ec);
        if (ec) {
            error = "cannot create " + parent.string() + ": " + ec.message();
            return false;
        }
    }
    const std::filesystem::path temp = output.string() + ".tmp";
    {
        std::ofstream out(temp, std::ios::binary);
        if (!out) {
            error = "cannot open " + temp.string();
            return false;
        }
        const euclyd::Status status = euclyd::write_binary(module, out);
        out.close();
        if (!status.ok) {
            std::filesystem::remove(temp);
            error = status.message;
            return false;
        }
    }
    std::error_code ec;
    std::filesystem::remove(output, ec);
    std::filesystem::rename(temp, output, ec);
    if (ec) {
        std::filesystem::remove(temp);
        error = "cannot replace " + output.string() + ": " + ec.message();
        return false;
    }
    return true;
}

}  // namespace

int main(int argc, char** argv) {
    std::string input;
    std::string output;
    bool optimize = false;
    bool dump = false;
    bool verbose = false;
    bool disassemble_only = false;
    bool show_help = false;
    bool show_version = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            show_help = true;
        } else if (arg == "--version") {
            show_version = true;
        } else if (arg == "--optimize" || arg == "-O") {
            optimize = true;
        } else if (arg == "--dump") {
            dump = true;
        } else if (arg == "--verbose" || arg == "-v") {
            verbose = true;
        } else if (arg == "--disassemble") {
            disassemble_only = true;
            if (i + 1 >= argc) {
                die("--disassemble needs a .bin path");
            }
            input = argv[++i];
        } else if (arg == "-o" || arg == "--output") {
            if (i + 1 >= argc) {
                die(arg + " needs a path");
            }
            output = argv[++i];
        } else if (!arg.empty() && arg[0] == '-') {
            die("unknown option " + arg);
        } else if (input.empty()) {
            input = arg;
        } else {
            die("unexpected argument " + arg);
        }
    }

    if (show_help) {
        std::cout << kUsage;
        return 0;
    }
    if (show_version) {
        std::cout << "euclyd-compiler " << EUCLYD_VERSION << "\n";
        return 0;
    }
    if (input.empty()) {
        std::cerr << kUsage;
        return 1;
    }

    if (disassemble_only) {
        std::ifstream in(std::filesystem::path(input), std::ios::binary);
        if (!in) {
            die("cannot open " + input);
        }
        euclyd::Module module;
        const euclyd::Status status = euclyd::read_binary(in, module);
        if (!status.ok) {
            die(status.message);
        }
        std::cout << euclyd::disassemble(module);
        return 0;
    }

    if (output.empty()) {
        die("missing -o <output.bin>\n\n" + std::string(kUsage));
    }

    euclyd::Module module;
    const euclyd::Status parsed = euclyd::load_model_file(input, module);
    if (!parsed.ok) {
        die(parsed.message);
    }
    if (optimize) {
        const euclyd::OptStats stats = euclyd::optimize(module);
        if (verbose) {
            std::cerr << "optimize: removed " << stats.removed_identity << " identity, " << stats.removed_dead
                      << " dead, " << stats.removed_symbols << " symbols\n";
        }
        const euclyd::Status checked = euclyd::validate(module);
        if (!checked.ok) {
            die(checked.message);
        }
    }
    if (verbose) {
        std::cerr << "note: " << module.symbols.size() << " symbols, " << module.ops.size() << " ops, flags 0x"
                  << std::hex << module.flags << std::dec << "\n";
    }
    std::string error;
    if (!write_file(std::filesystem::path(output), module, error)) {
        die(error);
    }
    if (dump) {
        std::cout << euclyd::disassemble(module);
    }
    return 0;
}
