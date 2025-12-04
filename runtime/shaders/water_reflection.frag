#version 150

uniform sampler2D envMap;
uniform vec4 waterColor;
uniform float time;
uniform vec3 cameraPosition;

in vec3 v_world_pos;
in vec3 v_world_normal;
in vec2 v_uv;

out vec4 fragColor;

vec2 direction_to_equirect(vec3 dir) {
    float phi = atan(dir.x, dir.z);
    float theta = acos(clamp(dir.y, -1.0, 1.0));
    return vec2(phi / (2.0 * 3.14159265) + 0.5, theta / 3.14159265);
}

void main() {
    vec3 view_dir = normalize(cameraPosition - v_world_pos);
    vec3 normal = normalize(v_world_normal);

    float wave_a = sin((v_uv.x + time * 0.12) * 18.0) * 0.04;
    float wave_b = cos((v_uv.y + time * 0.08) * 24.0) * 0.05;
    normal = normalize(vec3(normal.x + wave_a, normal.y + wave_b, normal.z + wave_a * 0.5));

    vec3 reflect_dir = reflect(-view_dir, normal);
    vec2 env_uv = direction_to_equirect(reflect_dir);
    vec3 reflection = texture(envMap, env_uv).rgb;

    float fresnel = pow(1.0 - max(dot(normal, -view_dir), 0.0), 4.0);
    vec3 color = mix(waterColor.rgb, reflection, fresnel);
    color += vec3(0.03) * (wave_a + wave_b);
    fragColor = vec4(color, 0.96);
}
