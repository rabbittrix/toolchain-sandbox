#include "euclyd/runtime.hpp"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

namespace {

const char* kUsage =
    "euclyd-run — execute a compiled Euclyd .bin image\n"
    "\n"
    "Usage:\n"
    "  euclyd-run <file.bin> [--set name=v1,v2,...]... [--json]\n"
    "  euclyd-run --version\n"
    "  euclyd-run --help\n"
    "\n"
    "Inputs that are not set run as zeros. Values must match the declared length.\n";

struct Binding {
    std::string name;
    std::vector<float> values;
};

void usage() { std::cerr << kUsage; }

bool parse_binding(const std::string& text, Binding& binding, std::string& error) {
    const std::size_t eq = text.find('=');
    if (eq == std::string::npos || eq == 0) {
        error = "expected name=v1,v2,...";
        return false;
    }
    binding.name = text.substr(0, eq);
    binding.values.clear();
    std::string rest = text.substr(eq + 1);
    if (rest.empty()) {
        error = "input '" + binding.name + "' has no values";
        return false;
    }
    std::stringstream stream(rest);
    std::string item;
    while (std::getline(stream, item, ',')) {
        if (item.empty()) {
            error = "empty value in '" + binding.name + "'";
            return false;
        }
        char* end = nullptr;
        const double parsed = std::strtod(item.c_str(), &end);
        if (end == item.c_str() || *end != '\0') {
            error = "invalid number '" + item + "'";
            return false;
        }
        binding.values.push_back(static_cast<float>(parsed));
    }
    return true;
}

std::string format_float(float value) {
    char buffer[64];
    std::snprintf(buffer, sizeof(buffer), "%.9g", static_cast<double>(value));
    return buffer;
}

}  // namespace

int main(int argc, char** argv) {
    std::string path;
    std::vector<Binding> bindings;
    bool as_json = false;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            std::cout << kUsage;
            return 0;
        }
        if (arg == "--version") {
            std::cout << "euclyd-run " << euclyd_version() << "\n";
            return 0;
        }
        if (arg == "--json") {
            as_json = true;
            continue;
        }
        if (arg == "--set") {
            if (i + 1 >= argc) {
                std::cerr << "euclyd-run: --set needs name=v1,v2,...\n";
                return 1;
            }
            Binding binding;
            std::string error;
            if (!parse_binding(argv[++i], binding, error)) {
                std::cerr << "euclyd-run: " << error << "\n";
                return 1;
            }
            bindings.push_back(std::move(binding));
            continue;
        }
        if (!arg.empty() && arg[0] == '-') {
            std::cerr << "euclyd-run: unknown option " << arg << "\n";
            usage();
            return 1;
        }
        if (!path.empty()) {
            std::cerr << "euclyd-run: unexpected argument " << arg << "\n";
            return 1;
        }
        path = arg;
    }
    if (path.empty()) {
        usage();
        return 1;
    }

    EuclydModel* model = nullptr;
    const int loaded = euclyd_load(path.c_str(), &model);
    if (loaded != 0) {
        std::cerr << "euclyd-run: " << euclyd_last_error(nullptr) << "\n";
        return 2;
    }

    const int input_count = euclyd_input_count(model);
    const int output_count = euclyd_output_count(model);
    std::vector<std::vector<float>> input_storage(static_cast<std::size_t>(input_count));
    std::vector<const float*> input_ptrs(static_cast<std::size_t>(input_count), nullptr);
    std::vector<std::string> input_names(static_cast<std::size_t>(input_count));
    std::vector<char> seen(static_cast<std::size_t>(input_count), 0);

    for (int i = 0; i < input_count; ++i) {
        const char* name = nullptr;
        std::uint32_t length = 0;
        euclyd_input_info(model, i, &name, &length);
        input_names[static_cast<std::size_t>(i)] = name != nullptr ? name : "";
        input_storage[static_cast<std::size_t>(i)].assign(length, 0.f);
    }
    for (const Binding& binding : bindings) {
        int found = -1;
        for (int i = 0; i < input_count; ++i) {
            if (input_names[static_cast<std::size_t>(i)] == binding.name) {
                found = i;
                break;
            }
        }
        if (found < 0) {
            std::cerr << "euclyd-run: unknown input '" << binding.name << "'\n";
            euclyd_free(model);
            return 2;
        }
        if (seen[static_cast<std::size_t>(found)]) {
            std::cerr << "euclyd-run: input '" << binding.name << "' set more than once\n";
            euclyd_free(model);
            return 2;
        }
        seen[static_cast<std::size_t>(found)] = 1;
        if (binding.values.size() != input_storage[static_cast<std::size_t>(found)].size()) {
            std::cerr << "euclyd-run: input '" << binding.name << "' expects "
                      << input_storage[static_cast<std::size_t>(found)].size() << " values, got "
                      << binding.values.size() << "\n";
            euclyd_free(model);
            return 2;
        }
        input_storage[static_cast<std::size_t>(found)] = binding.values;
    }
    for (int i = 0; i < input_count; ++i) {
        input_ptrs[static_cast<std::size_t>(i)] = input_storage[static_cast<std::size_t>(i)].data();
    }

    std::vector<std::vector<float>> output_storage(static_cast<std::size_t>(output_count));
    std::vector<float*> output_ptrs(static_cast<std::size_t>(output_count), nullptr);
    std::vector<std::string> output_names(static_cast<std::size_t>(output_count));
    for (int i = 0; i < output_count; ++i) {
        const char* name = nullptr;
        std::uint32_t length = 0;
        euclyd_output_info(model, i, &name, &length);
        output_names[static_cast<std::size_t>(i)] = name != nullptr ? name : "";
        output_storage[static_cast<std::size_t>(i)].assign(length, 0.f);
        output_ptrs[static_cast<std::size_t>(i)] = output_storage[static_cast<std::size_t>(i)].data();
    }

    const int ran = euclyd_run(model, input_ptrs.empty() ? nullptr : input_ptrs.data(),
                               output_ptrs.empty() ? nullptr : output_ptrs.data());
    if (ran != 0) {
        std::cerr << "euclyd-run: " << euclyd_last_error(model) << "\n";
        euclyd_free(model);
        return 2;
    }

    if (as_json) {
        std::cout << "{";
        for (int i = 0; i < output_count; ++i) {
            if (i > 0) {
                std::cout << ",";
            }
            std::cout << "\"" << output_names[static_cast<std::size_t>(i)] << "\":[";
            const std::vector<float>& values = output_storage[static_cast<std::size_t>(i)];
            for (std::size_t n = 0; n < values.size(); ++n) {
                if (n > 0) {
                    std::cout << ",";
                }
                std::cout << format_float(values[n]);
            }
            std::cout << "]";
        }
        std::cout << "}\n";
    } else {
        for (int i = 0; i < output_count; ++i) {
            std::cout << output_names[static_cast<std::size_t>(i)] << " =";
            for (float value : output_storage[static_cast<std::size_t>(i)]) {
                std::cout << " " << format_float(value);
            }
            std::cout << "\n";
        }
    }
    euclyd_free(model);
    return 0;
}
