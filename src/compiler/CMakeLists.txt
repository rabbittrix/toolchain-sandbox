add_executable(euclyd_compiler
    compiler.cpp
    parser.cpp
    optimizer.cpp
)
set_target_properties(euclyd_compiler PROPERTIES OUTPUT_NAME euclyd-compiler)
target_link_libraries(euclyd_compiler PRIVATE euclyd_format)
euclyd_warnings(euclyd_compiler)
