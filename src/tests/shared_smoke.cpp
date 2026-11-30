#include "tcs/runtime.hpp"

#include <iostream>

int main() {
    const char* version = tcs_version();
    if (version == nullptr || version[0] == '\0') {
        std::cerr << "shared runtime did not export tcs_version\n";
        return 1;
    }
    std::cout << "shared runtime " << version << "\n";
    return 0;
}
