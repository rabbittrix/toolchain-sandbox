#include "euclyd/runtime.hpp"

#include <iostream>

int main() {
    const char* version = euclyd_version();
    if (version == nullptr || version[0] == '\0') {
        std::cerr << "shared runtime did not export euclyd_version\n";
        return 1;
    }
    std::cout << "shared runtime " << version << "\n";
    return 0;
}
