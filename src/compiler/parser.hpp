#pragma once

#include "format.hpp"

namespace euclyd {

Status load_model_file(const std::string& path, Module& module);
Status parse_model_text(const std::string& filename, const std::string& text, Module& module);

}  // namespace euclyd
