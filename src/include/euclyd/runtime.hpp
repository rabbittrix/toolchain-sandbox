#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(_WIN32) && defined(EUCLYD_RUNTIME_SHARED)
#    if defined(EUCLYD_RUNTIME_BUILD)
#        define EUCLYD_API __declspec(dllexport)
#    else
#        define EUCLYD_API __declspec(dllimport)
#    endif
#else
#    define EUCLYD_API
#endif

#ifdef __cplusplus
}
#endif

/* C++ linkage so the translation unit can store C++ members behind the pointer. */
typedef struct EuclydModel EuclydModel;

#ifdef __cplusplus
extern "C" {
#endif

/* 0 on success. Negative codes: -1 bad argument, -2 I/O, -3 bad image, -4 run. */
EUCLYD_API const char* euclyd_version(void);
EUCLYD_API int euclyd_load(const char* path, EuclydModel** model);
EUCLYD_API void euclyd_free(EuclydModel* model);
EUCLYD_API const char* euclyd_last_error(const EuclydModel* model);
EUCLYD_API const char* euclyd_model_name(const EuclydModel* model);
EUCLYD_API int euclyd_input_count(const EuclydModel* model);
EUCLYD_API int euclyd_output_count(const EuclydModel* model);
EUCLYD_API int euclyd_input_info(const EuclydModel* model, int index, const char** name, uint32_t* length);
EUCLYD_API int euclyd_output_info(const EuclydModel* model, int index, const char** name, uint32_t* length);

/* inputs[i] / outputs[i] follow declaration order. A null inputs pointer, or a
   null slot, fills that input with zeros. Every output slot is required. */
EUCLYD_API int euclyd_run(EuclydModel* model, const float* const* inputs, float** outputs);

#ifdef __cplusplus
}
#endif
