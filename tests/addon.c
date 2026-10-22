#include <node_api.h>

static napi_value square(napi_env env, napi_callback_info info) {
  size_t argc = 1;
  napi_value argv[1];
  int32_t value;
  if (napi_get_cb_info(env, info, &argc, argv, NULL, NULL) != napi_ok ||
      argc != 1 || napi_get_value_int32(env, argv[0], &value) != napi_ok) {
    napi_throw_type_error(env, NULL, "expected one int32");
    return NULL;
  }
  napi_value result;
  napi_create_int32(env, value * value, &result);
  return result;
}

static napi_value init(napi_env env, napi_value exports) {
  napi_value function;
  napi_create_function(env, "square", NAPI_AUTO_LENGTH, square, NULL, &function);
  napi_set_named_property(env, exports, "square", function);
  return exports;
}

NAPI_MODULE(ohos_napi_probe, init)
