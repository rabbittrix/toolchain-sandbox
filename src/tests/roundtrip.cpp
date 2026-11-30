#include "euclyd/runtime.hpp"
#include "format.hpp"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

namespace {

int fail(const std::string& message) {
    std::cerr << "roundtrip: " << message << "\n";
    return 1;
}

}  // namespace

int main() {
    euclyd::Module module;
    module.name = "add_one";
    module.symbols.push_back(euclyd::Symbol{"a", euclyd::SymbolKind::Input, 2, {}});
    module.symbols.push_back(euclyd::Symbol{"c", euclyd::SymbolKind::Output, 2, {}});
    module.symbols.push_back(euclyd::Symbol{"one", euclyd::SymbolKind::Const, 1, {1.f}});
    module.ops.push_back(euclyd::Op{euclyd::Opcode::Add, 1, 0, 2});

    const std::filesystem::path path = std::filesystem::temp_directory_path() / "euclyd-roundtrip.bin";
    {
        std::ofstream out(path, std::ios::binary);
        if (!out) {
            return fail("cannot write temp image");
        }
        const euclyd::Status status = euclyd::write_binary(module, out);
        if (!status.ok) {
            return fail(status.message);
        }
    }

    euclyd::Module loaded;
    {
        std::ifstream in(path, std::ios::binary);
        const euclyd::Status status = euclyd::read_binary(in, loaded);
        if (!status.ok) {
            return fail(status.message);
        }
    }
    if (loaded.name != module.name || loaded.ops.size() != 1 || loaded.symbols.size() != 3) {
        return fail("image did not round-trip");
    }
    if (std::fabs(loaded.symbols[2].literal[0] - 1.f) > 0.f) {
        return fail("const literal changed");
    }

    EuclydModel* model_handle = nullptr;
    if (euclyd_load(path.string().c_str(), &model_handle) != 0) {
        return fail(euclyd_last_error(nullptr));
    }
    const float input[2] = {10.f, 20.f};
    float output[2] = {0.f, 0.f};
    const float* inputs[] = {input};
    float* outputs[] = {output};
    if (euclyd_run(model_handle, inputs, outputs) != 0) {
        const std::string message = euclyd_last_error(model_handle);
        euclyd_free(model_handle);
        return fail(message);
    }
    euclyd_free(model_handle);
    std::filesystem::remove(path);
    if (output[0] != 11.f || output[1] != 21.f) {
        return fail("add_one produced the wrong tensor");
    }
    const char* version = euclyd_version();
    if (version == nullptr || version[0] == '\0') {
        return fail("missing version");
    }
    std::cout << "roundtrip ok " << version << "\n";
    return 0;
}
