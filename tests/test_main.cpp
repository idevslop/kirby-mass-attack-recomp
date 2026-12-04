#include <iostream>

#include "check.hpp"

void run_rom_tests();
void run_bus_tests();
void run_layout_tests();

int main() {
    run_rom_tests();
    run_bus_tests();
    run_layout_tests();

    std::cout << kma::test::checks << " checks, " << kma::test::failures
              << " failures\n";
    return kma::test::failures == 0 ? 0 : 1;
}
