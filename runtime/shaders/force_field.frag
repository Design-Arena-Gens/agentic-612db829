#version 150

uniform float time;
uniform vec4 shieldColor;

in vec3 v_world_pos;
in vec3 v_normal;
in float v_radius;

out vec4 fragColor;

float fbm(vec3 p) {
    float value = 0.0;
    float amplitude = 0.5;
    float frequency = 1.5;
    for (int i = 0; i < 4; ++i) {
        value += amplitude * sin(dot(p, vec3(1.3, 1.7, 1.1)) * frequency);
        p *= 1.9;
        amplitude *= 0.5;
    }
    return value;
}

void main() {
    vec3 normal = normalize(v_normal);
    float fresnel = pow(1.0 - max(dot(normal, normalize(v_world_pos)), 0.0), 3.0);
    float pulse = 0.5 + 0.5 * sin(time * 3.0 + v_radius * 0.25);
    float shimmer = fbm(v_world_pos * 0.08 + time * 0.6);
    float intensity = mix(0.55, 1.2, pulse) + shimmer * 0.15;
    vec3 color = shieldColor.rgb * intensity;
    float alpha = clamp(0.25 + fresnel * 0.75 + shimmer * 0.1, 0.2, 0.95);
    fragColor = vec4(color, alpha);
}
