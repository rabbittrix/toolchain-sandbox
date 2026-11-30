#include "euclyd/runtime.hpp"

#include "format.hpp"
#include "version.hpp"

#include <algorithm>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

struct EuclydModel {
    euclyd::Module module;
    std::vector<std::uint16_t> inputs;
    std::vector<std::uint16_t> outputs;
    std::string error;
};

namespace {

thread_local std::string g_load_error;

float broadcast_at(const std::vector<float>& data, std::size_t index) {
    if (data.size() == 1) {
        return data[0];
    }
    return data[index];
}

int execute(EuclydModel* model, const float* const* inputs, float** outputs) {
    const euclyd::Module& ir = model->module;
    std::vector<std::vector<float>> memory(ir.symbols.size());
    for (std::size_t i = 0; i < ir.symbols.size(); ++i) {
        memory[i].assign(ir.symbols[i].length, 0.f);
        if (ir.symbols[i].kind == euclyd::SymbolKind::Const) {
            memory[i] = ir.symbols[i].literal;
        }
    }
    std::size_t input_index = 0;
    for (std::uint16_t symbol_index : model->inputs) {
        const float* source = (inputs != nullptr) ? inputs[input_index] : nullptr;
        if (source != nullptr) {
            std::copy(source, source + memory[symbol_index].size(), memory[symbol_index].begin());
        }
        ++input_index;
    }

    for (std::size_t op_index = 0; op_index < ir.ops.size(); ++op_index) {
        const euclyd::Op& op = ir.ops[op_index];
        const std::vector<float> src0 = memory[op.src0];
        const bool binary = euclyd::opcode_arity(op.opcode) == 2;
        const std::vector<float> src1 = binary ? memory[op.src1] : std::vector<float>{};
        std::vector<float> result(memory[op.dst].size(), 0.f);
        try {
            switch (op.opcode) {
                case euclyd::Opcode::Add:
                case euclyd::Opcode::Sub:
                case euclyd::Opcode::Mul:
                    for (std::size_t i = 0; i < result.size(); ++i) {
                        const float left = broadcast_at(src0, i);
                        const float right = broadcast_at(src1, i);
                        if (op.opcode == euclyd::Opcode::Add) {
                            result[i] = left + right;
                        } else if (op.opcode == euclyd::Opcode::Sub) {
                            result[i] = left - right;
                        } else {
                            result[i] = left * right;
                        }
                    }
                    break;
                case euclyd::Opcode::Relu:
                    if (src0.size() != result.size()) {
                        model->error = "relu length mismatch";
                        return -4;
                    }
                    for (std::size_t i = 0; i < result.size(); ++i) {
                        result[i] = src0[i] > 0.f ? src0[i] : 0.f;
                    }
                    break;
                case euclyd::Opcode::Neg:
                    if (src0.size() != result.size()) {
                        model->error = "neg length mismatch";
                        return -4;
                    }
                    for (std::size_t i = 0; i < result.size(); ++i) {
                        result[i] = -src0[i];
                    }
                    break;
                case euclyd::Opcode::Sum: {
                    float acc = 0.f;
                    for (float value : src0) {
                        acc += value;
                    }
                    if (result.empty()) {
                        model->error = "sum destination is empty";
                        return -4;
                    }
                    result[0] = acc;
                    break;
                }
                default:
                    model->error = "unknown opcode";
                    return -4;
            }
        } catch (const std::exception& ex) {
            model->error = ex.what();
            return -4;
        }
        memory[op.dst] = std::move(result);
    }

    std::size_t output_index = 0;
    for (std::uint16_t symbol_index : model->outputs) {
        if (outputs == nullptr || outputs[output_index] == nullptr) {
            model->error = "null output buffer";
            return -1;
        }
        std::copy(memory[symbol_index].begin(), memory[symbol_index].end(), outputs[output_index]);
        ++output_index;
    }
    model->error.clear();
    return 0;
}

}  // namespace

const char* euclyd_version(void) { return EUCLYD_VERSION; }

int euclyd_load(const char* path, EuclydModel** model) {
    if (model == nullptr) {
        g_load_error = "model out-parameter is null";
        return -1;
    }
    *model = nullptr;
    if (path == nullptr) {
        g_load_error = "path is null";
        return -1;
    }
    try {
        std::ifstream in(std::filesystem::path(path), std::ios::binary);
        if (!in) {
            g_load_error = std::string("cannot open ") + path;
            return -2;
        }
        euclyd::Module ir;
        const euclyd::Status status = euclyd::read_binary(in, ir);
        if (!status.ok) {
            g_load_error = status.message;
            return -3;
        }
        auto* loaded = new EuclydModel();
        loaded->module = std::move(ir);
        for (std::uint16_t i = 0; i < loaded->module.symbols.size(); ++i) {
            const euclyd::SymbolKind kind = loaded->module.symbols[i].kind;
            if (kind == euclyd::SymbolKind::Input) {
                loaded->inputs.push_back(i);
            } else if (kind == euclyd::SymbolKind::Output) {
                loaded->outputs.push_back(i);
            }
        }
        *model = loaded;
        g_load_error.clear();
        return 0;
    } catch (const std::exception& ex) {
        g_load_error = ex.what();
        return -1;
    }
}

void euclyd_free(EuclydModel* model) { delete model; }

const char* euclyd_last_error(const EuclydModel* model) {
    if (model == nullptr) {
        return g_load_error.c_str();
    }
    return model->error.c_str();
}

const char* euclyd_model_name(const EuclydModel* model) {
    if (model == nullptr) {
        return "";
    }
    return model->module.name.c_str();
}

int euclyd_input_count(const EuclydModel* model) {
    if (model == nullptr) {
        return -1;
    }
    return static_cast<int>(model->inputs.size());
}

int euclyd_output_count(const EuclydModel* model) {
    if (model == nullptr) {
        return -1;
    }
    return static_cast<int>(model->outputs.size());
}

int euclyd_input_info(const EuclydModel* model, int index, const char** name, uint32_t* length) {
    if (model == nullptr || index < 0 || index >= euclyd_input_count(model)) {
        return -1;
    }
    const euclyd::Symbol& symbol = model->module.symbols[model->inputs[static_cast<std::size_t>(index)]];
    if (name != nullptr) {
        *name = symbol.name.c_str();
    }
    if (length != nullptr) {
        *length = symbol.length;
    }
    return 0;
}

int euclyd_output_info(const EuclydModel* model, int index, const char** name, uint32_t* length) {
    if (model == nullptr || index < 0 || index >= euclyd_output_count(model)) {
        return -1;
    }
    const euclyd::Symbol& symbol = model->module.symbols[model->outputs[static_cast<std::size_t>(index)]];
    if (name != nullptr) {
        *name = symbol.name.c_str();
    }
    if (length != nullptr) {
        *length = symbol.length;
    }
    return 0;
}

int euclyd_run(EuclydModel* model, const float* const* inputs, float** outputs) {
    if (model == nullptr) {
        g_load_error = "model is null";
        return -1;
    }
    try {
        return execute(model, inputs, outputs);
    } catch (const std::exception& ex) {
        model->error = ex.what();
        return -4;
    }
}
