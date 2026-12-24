# Compiles one index into its variants. The target `counted` is not built for an
# index without counters. The compiler and its flags come from
# the caller, and nothing here adds to them.
cmake_minimum_required(VERSION 3.25)
project(indexlab_plugin LANGUAGES CXX)

foreach(variant timed counted)
  add_library(${variant} MODULE EXCLUDE_FROM_ALL ${INDEXLAB_SOURCES})
  target_include_directories(${variant} PRIVATE ${INDEXLAB_SDK} ${INDEXLAB_INCLUDE_DIRS})
  set_target_properties(${variant} PROPERTIES
    PREFIX "" DEFINE_SYMBOL "" POSITION_INDEPENDENT_CODE OFF)
endforeach()
target_compile_definitions(counted PRIVATE INDEXLAB_COUNTED)
