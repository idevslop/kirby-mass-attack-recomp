#pragma once

#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <type_traits>

namespace kma::test {

inline int failures = 0;
inline int checks = 0;

template <typename T>
std::string display(const T& value) {
    if constexpr (std::is_enum_v<T>) {
        return std::to_string(static_cast<long long>(value));
    } else if constexpr (std::is_integral_v<T>) {
        return std::to_string(value);
    } else {
        std::ostringstream stream;
        stream << value;
        return stream.str();
    }
}

inline void fail(const char* file, int line, const std::string& message) {
    ++failures;
    std::cerr << file << ":" << line << ": " << message << "\n";
}

}  // namespace kma::test

#define CHECK(expression)                                                     \
    do {                                                                      \
        ++::kma::test::checks;                                                \
        if (!(expression)) {                                                  \
            ::kma::test::fail(__FILE__, __LINE__, "CHECK(" #expression ")");   \
        }                                                                     \
    } while (false)

#define CHECK_EQ(actual, expected)                                            \
    do {                                                                      \
        ++::kma::test::checks;                                                \
        const auto& check_actual = (actual);                                  \
        const auto& check_expected = (expected);                              \
        if (!(check_actual == check_expected)) {                              \
            ::kma::test::fail(                                                \
                __FILE__, __LINE__,                                           \
                std::string("CHECK_EQ(" #actual ", " #expected ") got ") +    \
                    ::kma::test::display(check_actual) + ", want " +          \
                    ::kma::test::display(check_expected));                    \
        }                                                                     \
    } while (false)
