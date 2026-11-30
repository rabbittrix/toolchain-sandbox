#pragma once

#include "format.hpp"

#include <cstddef>

namespace euclyd {

struct OptStats {
    std::size_t removed_identity = 0;
    std::size_t removed_dead = 0;
    std::size_t removed_symbols = 0;
};

// Identity elimination, then straight-line dead-code elimination.
// Sets kFlagOptimized on the module.
OptStats optimize(Module& module);

}  // namespace euclyd
