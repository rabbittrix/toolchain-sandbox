#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#if defined(_WIN32) && defined(TCS_RUNTIME_SHARED)
#    if defined(TCS_RUNTIME_BUILD)
#        define TCS_API __declspec(dllexport)
#    else
#        define TCS_API __declspec(dllimport)
#    endif
#else
#    define TCS_API
#endif

#ifdef __cplusplus
}
#endif

/* C++ linkage so the translation unit can store C++ members behind the pointer. */
typedef struct TCSModel TCSModel;

#ifdef __cplusplus
extern "C" {
#endif

/* 0 on success. Negative codes: -1 bad argument, -2 I/O, -3 bad image, -4 run. */
TCS_API const char* tcs_version(void);
TCS_API int tcs_load(const char* path, TCSModel** model);
TCS_API void tcs_free(TCSModel* model);
TCS_API const char* tcs_last_error(const TCSModel* model);
TCS_API const char* tcs_model_name(const TCSModel* model);
TCS_API int tcs_input_count(const TCSModel* model);
TCS_API int tcs_output_count(const TCSModel* model);
TCS_API int tcs_input_info(const TCSModel* model, int index, const char** name, uint32_t* length);
TCS_API int tcs_output_info(const TCSModel* model, int index, const char** name, uint32_t* length);

/* inputs[i] / outputs[i] follow declaration order. A null inputs pointer, or a
   null slot, fills that input with zeros. Every output slot is required. */
TCS_API int tcs_run(TCSModel* model, const float* const* inputs, float** outputs);

#ifdef __cplusplus
}
#endif
