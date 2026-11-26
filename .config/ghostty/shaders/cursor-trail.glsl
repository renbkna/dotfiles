// Cursor trail for Ghostty: when the cursor jumps, a tapered streak in the cursor's own colour
// runs from where it was to where it is and fades in TRAIL_SECONDS. Moves of a few cells, such
// as typing, draw nothing, so text entry stays still. The colour comes from the terminal, so the
// effect follows whichever theme is loaded.

const float TRAIL_SECONDS = 0.22;
// Jumps shorter than MIN_JUMP_CELLS cursor widths leave no trail; the trail reaches full
// strength at FULL_JUMP_CELLS.
const float MIN_JUMP_CELLS = 3.0;
const float FULL_JUMP_CELLS = 8.0;
const float TRAIL_STRENGTH = 0.55;
const float GLOW_STRENGTH = 0.10;

vec2 cursorCenter(vec4 cursor) {
    // .xy is the cursor's top-left corner, with y growing upwards.
    return vec2(cursor.x + cursor.z * 0.5, cursor.y - cursor.w * 0.5);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec4 screen = texture(iChannel0, fragCoord / iResolution.xy);
    fragColor = screen;

    vec2 current = cursorCenter(iCurrentCursor);
    vec2 previous = cursorCenter(iPreviousCursor);
    vec2 size = iCurrentCursor.zw;
    float cell = max(size.y * 0.5, 1.0);

    // Full-screen programs hide the cursor while they redraw; their jumps leave no trail.
    if (iCursorVisible.x <= 0.0) return;

    float progress = clamp((iTime - iTimeCursorChange) / TRAIL_SECONDS, 0.0, 1.0);
    if (progress >= 1.0) return;

    float jump = length(current - previous);
    float strength = smoothstep(MIN_JUMP_CELLS * cell, FULL_JUMP_CELLS * cell, jump);
    if (strength <= 0.0) return;

    // The tail leaves the old position and catches up with the cursor, easing out.
    float eased = 1.0 - pow(1.0 - progress, 3.0);
    vec2 tail = mix(previous, current, eased);

    vec2 toPoint = fragCoord - tail;
    vec2 along = current - tail;
    float alongLength = max(dot(along, along), 0.0001);
    float position = clamp(dot(toPoint, along) / alongLength, 0.0, 1.0);
    float distanceToTrail = length(toPoint - along * position);

    // Thin at the tail, half a cursor high where it meets the cursor.
    float radius = mix(1.0, size.y * 0.30, position);
    float trail = 1.0 - smoothstep(radius - 1.0, radius + 1.0, distanceToTrail);
    float glow = exp(-distanceToTrail / (size.y * 0.9)) * GLOW_STRENGTH;

    float fade = (1.0 - progress) * strength;
    float amount = clamp((trail * TRAIL_STRENGTH * position + glow) * fade, 0.0, 1.0);
    fragColor = vec4(mix(screen.rgb, iCurrentCursorColor.rgb, amount), max(screen.a, amount));
}
