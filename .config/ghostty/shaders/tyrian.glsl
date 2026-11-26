// When the cursor jumps, as it does to the new prompt after Enter, a thin streak in the
// cursor's own colour runs from where it was to where it is and fades. Typing draws nothing.
// A shader cannot see keys, so any jump of TRAIL_MIN_CELLS or more draws it.

const float TRAIL = 0.35;
const float TRAIL_SECONDS = 0.25;
// Jumps shorter than TRAIL_MIN_CELLS cell widths leave no trail; full strength at TRAIL_FULL_CELLS.
const float TRAIL_MIN_CELLS = 3.0;
const float TRAIL_FULL_CELLS = 6.0;

vec2 cursorCenter(vec4 cursor) {
    // .xy is the cursor's top-left corner, with y growing upwards.
    return vec2(cursor.x + cursor.z * 0.5, cursor.y - cursor.w * 0.5);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec4 screen = texture(iChannel0, fragCoord / iResolution.xy);
    fragColor = screen;
    // Full-screen programs hide the cursor while they redraw; their jumps leave no trail.
    if (iCursorVisible.x <= 0.0) return;

    vec2 current = cursorCenter(iCurrentCursor);
    vec2 previous = cursorCenter(iPreviousCursor);
    vec2 size = iCurrentCursor.zw;

    float progress = clamp((iTime - iTimeCursorChange) / TRAIL_SECONDS, 0.0, 1.0);
    float cell = max(size.y * 0.5, 1.0);
    float strength = smoothstep(
        TRAIL_MIN_CELLS * cell, TRAIL_FULL_CELLS * cell, length(current - previous));
    if (progress >= 1.0 || strength <= 0.0) return;

    // The tail leaves the old position and catches up with the cursor, easing out.
    vec2 tail = mix(previous, current, 1.0 - pow(1.0 - progress, 3.0));
    vec2 toPoint = fragCoord - tail;
    vec2 along = current - tail;
    float position = clamp(dot(toPoint, along) / max(dot(along, along), 0.0001), 0.0, 1.0);
    float distanceToTrail = length(toPoint - along * position);

    float radius = mix(1.0, size.y * 0.22, position);
    float core = (1.0 - smoothstep(radius - 1.0, radius + 1.0, distanceToTrail)) * position;
    float amount = clamp(core * (1.0 - progress) * strength * TRAIL, 0.0, 1.0);
    fragColor = vec4(mix(screen.rgb, iCurrentCursorColor.rgb, amount), max(screen.a, amount));
}
