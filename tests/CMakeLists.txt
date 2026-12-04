add_executable(kma_tests
    test_main.cpp
    test_rom.cpp
    test_bus.cpp
    test_layout.cpp
)

target_link_libraries(kma_tests PRIVATE kma_core)
target_include_directories(kma_tests PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})

add_test(NAME kma_tests COMMAND kma_tests)
