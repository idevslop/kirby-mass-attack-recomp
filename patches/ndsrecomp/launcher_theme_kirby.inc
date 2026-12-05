// "Kirby Mass Attack Recomp" monochrome theme. Mirrors the desktop launcher:
// an ink-black ground, a near-black panel, a single white accent, and neutral
// grey state text. Flat (no CRT scanlines): the DS panels are LCDs.
static inline LauncherTheme launcher_theme_kirby(void) {
    LauncherTheme t = launcher_theme_default();   // inherit spacing/type/dims
    t.background      = lng_rgba(0.043f, 0.043f, 0.043f, 1.0f); // #0B0B0B
    t.background2     = lng_rgba(0.067f, 0.067f, 0.067f, 1.0f); // #111111
    t.panel           = lng_rgba(0.067f, 0.067f, 0.067f, 1.0f); // #111111
    t.panel_hovered   = lng_rgba(0.165f, 0.165f, 0.165f, 1.0f); // #2A2A2A
    t.control         = lng_rgba(0.102f, 0.102f, 0.102f, 1.0f); // #1A1A1A
    t.control_hovered = lng_rgba(0.165f, 0.165f, 0.165f, 1.0f); // #2A2A2A
    t.border          = lng_rgba(0.165f, 0.165f, 0.165f, 1.0f); // #2A2A2A
    t.accent          = lng_rgba(0.949f, 0.949f, 0.949f, 1.0f); // #F2F2F2
    t.accent_dim      = lng_rgba(0.659f, 0.659f, 0.659f, 1.0f); // #A8A8A8
    t.accent_text     = lng_rgba(0.043f, 0.043f, 0.043f, 1.0f); // ink on white
    t.accent2         = t.accent;                                // single accent
    t.text            = lng_rgba(0.949f, 0.949f, 0.949f, 1.0f); // #F2F2F2
    t.text_muted      = lng_rgba(0.659f, 0.659f, 0.659f, 1.0f); // #A8A8A8
    t.good            = lng_rgba(0.780f, 0.780f, 0.780f, 1.0f); // #C7C7C7
    t.warn            = lng_rgba(0.890f, 0.890f, 0.890f, 1.0f); // #E3E3E3
    t.focus_ring      = t.accent;
    t.scanline        = lng_rgba(0.0f, 0.0f, 0.0f, 0.0f);
    t.scanlines       = 0;
    return t;
}
