#----------------------------------------------------------------
# Generated CMake target import file for configuration "Release".
#----------------------------------------------------------------

# Commands may need to know the format version.
set(CMAKE_IMPORT_FILE_VERSION 1)

# Import target "euclyd::euclyd_runtime" for configuration "Release"
set_property(TARGET euclyd::euclyd_runtime APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(euclyd::euclyd_runtime PROPERTIES
  IMPORTED_LINK_INTERFACE_LANGUAGES_RELEASE "CXX"
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/lib/euclyd_runtime.lib"
  )

list(APPEND _cmake_import_check_targets euclyd::euclyd_runtime )
list(APPEND _cmake_import_check_files_for_euclyd::euclyd_runtime "${_IMPORT_PREFIX}/lib/euclyd_runtime.lib" )

# Import target "euclyd::euclyd_runtime_shared" for configuration "Release"
set_property(TARGET euclyd::euclyd_runtime_shared APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(euclyd::euclyd_runtime_shared PROPERTIES
  IMPORTED_IMPLIB_RELEASE "${_IMPORT_PREFIX}/lib/euclyd_runtime_shared.lib"
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/bin/euclyd_runtime.dll"
  )

list(APPEND _cmake_import_check_targets euclyd::euclyd_runtime_shared )
list(APPEND _cmake_import_check_files_for_euclyd::euclyd_runtime_shared "${_IMPORT_PREFIX}/lib/euclyd_runtime_shared.lib" "${_IMPORT_PREFIX}/bin/euclyd_runtime.dll" )

# Import target "euclyd::euclyd_format" for configuration "Release"
set_property(TARGET euclyd::euclyd_format APPEND PROPERTY IMPORTED_CONFIGURATIONS RELEASE)
set_target_properties(euclyd::euclyd_format PROPERTIES
  IMPORTED_LINK_INTERFACE_LANGUAGES_RELEASE "CXX"
  IMPORTED_LOCATION_RELEASE "${_IMPORT_PREFIX}/lib/euclyd_format.lib"
  )

list(APPEND _cmake_import_check_targets euclyd::euclyd_format )
list(APPEND _cmake_import_check_files_for_euclyd::euclyd_format "${_IMPORT_PREFIX}/lib/euclyd_format.lib" )

# Commands beyond this point should not need to know the version.
set(CMAKE_IMPORT_FILE_VERSION)
