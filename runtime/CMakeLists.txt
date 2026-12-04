add_library(kma_core STATIC
    src/rom.cpp
    src/bus.cpp
    src/layout.cpp
)

target_include_directories(kma_core PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/include)
target_compile_features(kma_core PUBLIC cxx_std_20)

add_executable(kma src/main.cpp)
target_link_libraries(kma PRIVATE kma_core)
