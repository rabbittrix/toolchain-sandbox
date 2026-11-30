add_executable(tcs_compiler
    compiler.cpp
    parser.cpp
    optimizer.cpp
)
set_target_properties(tcs_compiler PROPERTIES OUTPUT_NAME tcs-compiler)
target_link_libraries(tcs_compiler PRIVATE tcs_format)
tcs_warnings(tcs_compiler)
