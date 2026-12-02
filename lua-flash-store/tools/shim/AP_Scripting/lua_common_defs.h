#pragma once
#define SCRIPTING_DIRECTORY "./scripts"
int lua_get_current_env_ref();
const char* lua_get_modules_path();
void lua_abort(void) __attribute__((noreturn));
unsigned int lua_image_file_key(const char *filename);
