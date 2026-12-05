// KMA per-screen window sizing.
//
// Included inside frontend.cpp before create_presentation() by
// tools/build_runner.py. The game windows are fixed-size; these helpers map
// the launcher's top/bottom scale choices to desktop pixels and keep a
// separate-layout pair on screen together.

struct KmaWindowSize {
    int width = 0;
    int height = 0;
};

static KmaWindowSize kma_fit_window(
        int native_width, int native_height, int scale,
        float coordinate_scale, int usable_width, int usable_height) {
    const double dpi =
        (std::isfinite(coordinate_scale) && coordinate_scale > 0.0f)
            ? coordinate_scale : 1.0;
    double factor = std::clamp(scale, 1, 8) * dpi;
    if (usable_width > 96)
        factor = std::min(factor, (usable_width - 96.0) / native_width);
    if (usable_height > 80)
        factor = std::min(factor, (usable_height - 80.0) / native_height);
    KmaWindowSize size;
    size.width = std::max(
        1, static_cast<int>(std::lround(native_width * factor)));
    size.height = std::max(
        1, static_cast<int>(std::lround(native_height * factor)));
    return size;
}

static void kma_fit_separate_pair(
        int top_native_width, int bottom_native_width,
        int top_scale, int bottom_scale, float coordinate_scale,
        int usable_width, int usable_height,
        KmaWindowSize* top, KmaWindowSize* bottom) {
    *top = kma_fit_window(top_native_width, kScreenHeight, top_scale,
                          coordinate_scale, usable_width, usable_height);
    *bottom = kma_fit_window(bottom_native_width, kScreenHeight, bottom_scale,
                             coordinate_scale, usable_width, usable_height);
    // Fit the pair side by side with a 32 px gap and desktop margins.
    if (usable_width > 96) {
        const double available = usable_width - 96.0 - 32.0;
        const double combined = top->width + bottom->width;
        if (available > 0 && combined > available) {
            const double shrink = available / combined;
            top->width = std::max(
                1, static_cast<int>(std::lround(top->width * shrink)));
            top->height = std::max(
                1, static_cast<int>(std::lround(top->height * shrink)));
            bottom->width = std::max(
                1, static_cast<int>(std::lround(bottom->width * shrink)));
            bottom->height = std::max(
                1, static_cast<int>(std::lround(bottom->height * shrink)));
        }
    }
}
