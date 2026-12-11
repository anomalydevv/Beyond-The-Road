#version 330

in vec2 fragTexCoord;
in vec4 fragColor;

out vec4 finalColor;

uniform vec2 u_resolution;
uniform vec2 u_origin;
uniform vec2 u_target;
uniform float u_width;
uniform float u_glow;
uniform float u_time;
uniform float u_intensity;
uniform vec4 u_color;

float distanceToSegment(vec2 p, vec2 a, vec2 b)
{
    vec2 ab = b - a;
    float denom = max(dot(ab, ab), 0.000001);
    float t = clamp(dot(p - a, ab) / denom, 0.0, 1.0);
    return length(p - (a + ab * t));
}

void main()
{
    vec2 pixel = fragTexCoord * u_resolution;
    float dist = distanceToSegment(pixel, u_origin, u_target);

    float core = 1.0 - smoothstep(0.0, max(u_width, 0.5), dist);
    float glow = 1.0 - smoothstep(0.0, max(u_glow, 1.0), dist);
    float flicker = 0.85 + 0.15 * sin(u_time * 42.0 + pixel.x * 0.05);

    float energy = (core + glow * 0.35) * flicker * u_intensity;
    vec3 rgb = u_color.rgb * energy;
    float alpha = clamp(energy * u_color.a, 0.0, 1.0);

    finalColor = vec4(rgb, alpha);
}
