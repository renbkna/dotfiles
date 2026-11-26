// Glaze: when Enter lands the cursor on a new prompt, a narrow slanted highlight runs once across
// the prompt's two rows, left to right, the way light runs along the glazed chrome of the
// wallpaper. The glyphs it crosses (text, the margin rule, the right-hand logos) take a light
// cobalt; the glass between them gets only a faint sheen. Every other row stays as it is.
// Typing moves the cursor right, never down, so it draws nothing.
//
// A shader cannot see keys, so "Enter" is read from the cursor: it moved down a row or more and
// landed within LANDING_COLUMNS of the left edge. Starship draws the prompt's first line to the
// right edge before it drops to the second, so the last move is often a single row. Typing past
// the right edge wraps the same way and also lights the prompt.

const float SWEEP_SECONDS = 0.42;
// Half-width of the highlight, in cell heights.
const float BAND = 0.9;
// Horizontal lean of the highlight per unit of height, like the wallpaper's diagonal streaks.
const float SLANT = 0.7;
// How far a lit glyph, and the glass between glyphs, move towards the highlight colour at the
// band's centre.
const float SHINE = 0.7;
const float SHEEN = 0.045;
const float MIN_DROP_ROWS = 0.75;
const float LANDING_COLUMNS = 8.0;
// The prompt's rows: the cursor's row and the context row above it.
const float PROMPT_ROWS = 2.0;

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec4 screen = texture(iChannel0, fragCoord / iResolution.xy);
    fragColor = screen;
    if (iCursorVisible.x <= 0.0) return;

    float elapsed = iTime - iTimeCursorChange;
    if (elapsed >= SWEEP_SECONDS) return;

    // .xy is the cursor's top-left corner with y growing upwards; .w is the cell height, and a
    // cell is about half as wide as it is tall.
    float row = iCurrentCursor.w;
    float column = row * 0.5;
    float drop = iPreviousCursor.y - iCurrentCursor.y;
    if (drop < MIN_DROP_ROWS * row || iCurrentCursor.x > LANDING_COLUMNS * column + 64.0) return;

    float bottom = iCurrentCursor.y - row;
    float top = iCurrentCursor.y + (PROMPT_ROWS - 1.0) * row;
    if (fragCoord.y < bottom || fragCoord.y > top) return;

    float progress = elapsed / SWEEP_SECONDS;
    float eased = 1.0 - pow(1.0 - progress, 2.0);
    float band = BAND * row;
    float lean = (fragCoord.y - bottom) * SLANT;
    float centre = mix(-band, iResolution.x + (top - bottom) * SLANT + band, eased);
    float offset = (fragCoord.x + lean - centre) / band;
    // Soft top and bottom edges, so the streak fades out instead of ending at a row boundary.
    float edge = smoothstep(0.0, 0.35 * row, fragCoord.y - bottom) *
        smoothstep(0.0, 0.35 * row, top - fragCoord.y);
    float light = exp(-offset * offset) * edge;

    // Glyph pixels stand out from the background. The highlight is the cursor colour, paling
    // towards white at the band's centre, so near-white text still visibly takes it.
    float glyph = smoothstep(0.06, 0.28, distance(screen.rgb, iBackgroundColor));
    vec3 highlight = mix(iCurrentCursorColor.rgb, vec3(1.0), 0.45 * smoothstep(0.5, 1.0, light));
    float amount = light * mix(SHEEN, SHINE, glyph) * (1.0 - progress * progress);
    fragColor = vec4(mix(screen.rgb, highlight, amount), screen.a);
}
