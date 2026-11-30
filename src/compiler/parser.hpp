#pragma once

#include "format.hpp"

namespace tcs {

Status load_model_file(const std::string& path, Module& module);
Status parse_model_text(const std::string& filename, const std::string& text, Module& module);

}  // namespace tcs
