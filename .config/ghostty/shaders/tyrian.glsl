// Tyrian light for Ghostty. One pass that lights the terminal from the loaded theme, so it
// follows whichever variant is active:
//   wash      accent light (palette 5) falling from the top-left corner
//   vignette  edges fall off, so the text area is the brightest part of the window
//   bloom     bright text and images glow a little into the dark around them
//   grain     static noise that hides banding on the translucent background
//   halo      the cursor lights the cells around it
//   trail     a tapered streak follows the cursor when it jumps; typing draws nothing
//   focus     an unfocused terminal greys and dims; focus fades the light back in
// Each strength is a constant; 0.0 switches that effect off.

const float WASH = 0.04;
const float VIGNETTE = 0.12;
const float BLOOM = 0.08;
const float BLOOM_RADIUS = 7.0;
const float GRAIN = 0.005;
const float HALO = 0.10;
const float TRAIL = 0.50;
const float TRAIL_SECONDS = 0.30;
// Jumps shorter than TRAIL_MIN_CELLS cell widths leave no trail; full strength at TRAIL_FULL_CELLS.
const float TRAIL_MIN_CELLS = 3.0;
const float TRAIL_FULL_CELLS = 6.0;
const float UNFOCUSED_GREY = 0.25;
const float UNFOCUSED_DIM = 0.15;
const float FOCUS_SECONDS = 0.25;

float luminance(vec3 color) {
    return dot(color, vec3(0.2126, 0.7152, 0.0722));
}

float hash(vec2 point) {
    return fract(sin(dot(point, vec2(12.9898, 78.233))) * 43758.5453);
}

vec2 cursorCenter(vec4 cursor) {
    // .xy is the cursor's top-left corner, with y growing upwards.
    return vec2(cursor.x + cursor.z * 0.5, cursor.y - cursor.w * 0.5);
}

// What the screen holds above the background's own brightness, at one point.
vec3 lightAt(vec2 fragCoord, float floorLuminance) {
    vec3 color = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    return color * smoothstep(floorLuminance + 0.10, floorLuminance + 0.45, luminance(color));
}

vec3 bloom(vec2 fragCoord, float floorLuminance) {
    vec3 sum = vec3(0.0);
    float weights = 0.0;
    // A golden-angle spiral: 24 taps spread evenly over a disc, weighted as a Gaussian, so the
    // glow is a soft disc and not copies of the glyph.
    for (int tap = 0; tap < 24; tap++) {
        float radius = BLOOM_RADIUS * sqrt((float(tap) + 0.5) / 24.0);
        float angle = float(tap) * 2.399963;
        float weight = exp(-2.0 * radius * radius / (BLOOM_RADIUS * BLOOM_RADIUS));
        sum += lightAt(fragCoord + radius * vec2(cos(angle), sin(angle)), floorLuminance) * weight;
        weights += weight;
    }
    return sum / weights;
}

float trailAmount(vec2 fragCoord, vec2 current, vec2 previous, vec2 size) {
    float progress = clamp((iTime - iTimeCursorChange) / TRAIL_SECONDS, 0.0, 1.0);
    float cell = max(size.y * 0.5, 1.0);
    float strength = smoothstep(
        TRAIL_MIN_CELLS * cell, TRAIL_FULL_CELLS * cell, length(current - previous));
    if (progress >= 1.0 || strength <= 0.0) return 0.0;

    // The tail leaves the old position and catches up with the cursor, easing out.
    vec2 tail = mix(previous, current, 1.0 - pow(1.0 - progress, 3.0));
    vec2 toPoint = fragCoord - tail;
    vec2 along = current - tail;
    float position = clamp(dot(toPoint, along) / max(dot(along, along), 0.0001), 0.0, 1.0);
    float distanceToTrail = length(toPoint - along * position);

    float radius = mix(1.0, size.y * 0.30, position);
    float core = (1.0 - smoothstep(radius - 1.0, radius + 1.0, distanceToTrail)) * position;
    float glow = exp(-distanceToTrail / (size.y * 0.9)) * 0.15;
    return (core + glow) * (1.0 - progress) * strength;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec4 screen = texture(iChannel0, uv);
    vec3 color = screen.rgb;
    float alpha = screen.a;

    float focus = iFocus > 0
        ? smoothstep(0.0, 1.0, clamp((iTime - iTimeFocus) / FOCUS_SECONDS, 0.0, 1.0))
        : 0.0;
    float floorLuminance = luminance(iBackgroundColor);

    color += bloom(fragCoord, floorLuminance) * BLOOM;

    // The corner is the window's top-left; distances use the short side so the pool is round.
    vec2 fromCorner = (fragCoord - vec2(0.0, iResolution.y)) / min(iResolution.x, iResolution.y);
    color += iPalette[5] * exp(-length(fromCorner) * 3.0) * WASH * mix(0.35, 1.0, focus);

    color *= 1.0 - smoothstep(0.55, 1.35, length((uv - 0.5) * 2.0)) * VIGNETTE;
    color += (hash(fragCoord) - 0.5) * GRAIN;

    if (iCursorVisible.x > 0.0 && focus > 0.0) {
        vec2 current = cursorCenter(iCurrentCursor);
        vec2 size = iCurrentCursor.zw;
        vec3 cursorColor = iCurrentCursorColor.rgb;

        float halo = exp(-length(fragCoord - current) / (size.y * 1.6)) * HALO * focus;
        color += cursorColor * halo;

        float trail = clamp(
            trailAmount(fragCoord, current, cursorCenter(iPreviousCursor), size) * TRAIL, 0.0, 1.0);
        color = mix(color, cursorColor, trail);
        alpha = max(alpha, trail);
    }

    float unfocused = 1.0 - focus;
    color = mix(color, vec3(luminance(color)), UNFOCUSED_GREY * unfocused);
    color *= 1.0 - UNFOCUSED_DIM * unfocused;

    fragColor = vec4(color, alpha);
}
