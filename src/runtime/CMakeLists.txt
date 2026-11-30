set(EUCLYD_RUNTIME_SOURCES runtime.cpp)

add_library(euclyd_runtime STATIC ${EUCLYD_RUNTIME_SOURCES})
target_include_directories(euclyd_runtime PUBLIC
    $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)
target_link_libraries(euclyd_runtime PUBLIC euclyd_format)
euclyd_warnings(euclyd_runtime)

add_library(euclyd_runtime_shared SHARED ${EUCLYD_RUNTIME_SOURCES})
set_target_properties(euclyd_runtime_shared PROPERTIES
    OUTPUT_NAME euclyd_runtime
    ARCHIVE_OUTPUT_NAME euclyd_runtime_shared
)
target_include_directories(euclyd_runtime_shared PUBLIC
    $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)
target_compile_definitions(euclyd_runtime_shared
    PRIVATE EUCLYD_RUNTIME_BUILD EUCLYD_RUNTIME_SHARED
    INTERFACE EUCLYD_RUNTIME_SHARED
)
target_link_libraries(euclyd_runtime_shared PRIVATE euclyd_format)
euclyd_warnings(euclyd_runtime_shared)

add_executable(euclyd_run euclyd_run.cpp)
set_target_properties(euclyd_run PROPERTIES OUTPUT_NAME euclyd-run)
target_link_libraries(euclyd_run PRIVATE euclyd_runtime)
euclyd_warnings(euclyd_run)

add_executable(euclyd_roundtrip ${CMAKE_SOURCE_DIR}/tests/roundtrip.cpp)
target_link_libraries(euclyd_roundtrip PRIVATE euclyd_runtime)
euclyd_warnings(euclyd_roundtrip)

add_executable(euclyd_shared_smoke ${CMAKE_SOURCE_DIR}/tests/shared_smoke.cpp)
target_link_libraries(euclyd_shared_smoke PRIVATE euclyd_runtime_shared)
set_target_properties(euclyd_shared_smoke PROPERTIES
    BUILD_RPATH "$<TARGET_FILE_DIR:euclyd_runtime_shared>"
)
euclyd_warnings(euclyd_shared_smoke)
