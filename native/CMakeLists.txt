# The native tools of IndexLab. The compiler and its flags come from the caller.
cmake_minimum_required(VERSION 3.25)
project(indexlab_native LANGUAGES CXX)
option(INDEXLAB_BUILD_TESTS "Build the native tests" OFF)

include_directories(../include)

add_executable(runner runner/main.cpp)
target_include_directories(runner SYSTEM PRIVATE ../third_party)
target_link_libraries(runner PRIVATE ${CMAKE_DL_LIBS})

add_executable(generator EXCLUDE_FROM_ALL generators/main.cpp generators/generate.cpp)

if(INDEXLAB_BUILD_TESTS)
  add_executable(native_tests tests/native_tests.cpp generators/generate.cpp)
  target_include_directories(native_tests SYSTEM PRIVATE ../third_party)
  target_compile_options(native_tests PRIVATE -Wall -Wextra -Werror)
endif()
