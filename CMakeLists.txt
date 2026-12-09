cmake_minimum_required(VERSION 3.24)
if(CMAKE_GENERATOR MATCHES "^Visual Studio")
    message(FATAL_ERROR "Use Ninja for g++: cmake -S . -B build-mingw -G Ninja")
endif()
find_program(GAME_GCC NAMES gcc REQUIRED)
find_program(GAME_GXX NAMES g++ REQUIRED)
set(CMAKE_C_COMPILER "${GAME_GCC}" CACHE FILEPATH "C compiler" FORCE)
set(CMAKE_CXX_COMPILER "${GAME_GXX}" CACHE FILEPATH "C++ compiler" FORCE)
project(The_wild_West LANGUAGES C CXX RC)
if(NOT MINGW OR NOT CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
    message(FATAL_ERROR "This game requires MinGW g++ on Windows.")
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()
set(FETCHCONTENT_UPDATES_DISCONNECTED ON)
include(FetchContent)

set(BUILD_SHARED_LIBS OFF CACHE BOOL "" FORCE)
set(SFML_USE_STATIC_STD_LIBS ON CACHE BOOL "" FORCE)
set(SFML_USE_SYSTEM_DEPS OFF CACHE BOOL "" FORCE)
set(SFML_BUILD_NETWORK OFF CACHE BOOL "" FORCE)
set(SFML_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
set(SFML_BUILD_TEST_SUITE OFF CACHE BOOL "" FORCE)
set(JSON_BuildTests OFF CACHE BOOL "" FORCE)
set(JSON_Install OFF CACHE BOOL "" FORCE)

FetchContent_Declare(sfml
    GIT_REPOSITORY https://github.com/SFML/SFML.git
    GIT_TAG 3.0.2 GIT_SHALLOW TRUE)
FetchContent_Declare(nlohmann_json
    GIT_REPOSITORY https://github.com/nlohmann/json.git
    GIT_TAG v3.11.3 GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(sfml nlohmann_json)

add_custom_target(The_wild_West_dependencies
    COMMAND ${CMAKE_COMMAND}
        "-DSOURCE=${CMAKE_CURRENT_SOURCE_DIR}"
        "-DDOWNLOADS=${CMAKE_BINARY_DIR}/downloads"
        -P "${CMAKE_CURRENT_SOURCE_DIR}/GenerationMAP/PrepareDependencies.cmake"
    USES_TERMINAL VERBATIM)

add_executable(The_wild_West WIN32 The_wild_West.cpp assets/icons/The_wild_West.rc)
target_include_directories(The_wild_West PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/assets/icons")
set_source_files_properties(assets/icons/The_wild_West.rc PROPERTIES
    OBJECT_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/assets/icons/The_wild_West.ico")
add_dependencies(The_wild_West The_wild_West_dependencies)
target_link_libraries(The_wild_West PRIVATE
    SFML::Graphics SFML::Window SFML::Audio SFML::System
    nlohmann_json::nlohmann_json opengl32 gdi32)
target_compile_definitions(The_wild_West PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN)
set_target_properties(The_wild_West PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/$<0:>")
target_compile_options(The_wild_West PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:-finput-charset=UTF-8>")
target_link_options(The_wild_West PRIVATE -static -static-libgcc -static-libstdc++)
