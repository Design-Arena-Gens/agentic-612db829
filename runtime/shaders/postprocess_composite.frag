#version 150

uniform sampler2D sceneTex;
uniform sampler2D depthTex;
uniform sampler2D noiseTex;

uniform mat4 projectionMatrix;
uniform mat4 invProjectionMatrix;
uniform vec2 cameraNearFar;
uniform float bloomStrength;
uniform float exposure;
uniform vec3 ssaoKernel[32];
uniform int ssaoKernelSize;

in vec2 v_uv;
out vec4 fragColor;

const float PI = 3.14159265359;

vec3 reconstruct_view_position(vec2 uv, float depth) {
    float z = depth * 2.0 - 1.0;
    vec4 clip = vec4(uv * 2.0 - 1.0, z, 1.0);
    vec4 view = invProjectionMatrix * clip;
    return view.xyz / view.w;
}

float linearize_depth(float depth) {
    float n = cameraNearFar.x;
    float f = cameraNearFar.y;
    return (2.0 * n) / (f + n - depth * (f - n));
}

vec3 estimate_normal(vec3 pos_view) {
    vec3 dx = dFdx(pos_view);
    vec3 dy = dFdy(pos_view);
    return normalize(cross(dx, dy));
}

float compute_ssao(vec3 pos_view, vec3 normal) {
    vec2 noise_scale = vec2(textureSize(sceneTex, 0)) / 4.0;
    vec3 random_vec = texture(noiseTex, v_uv * noise_scale).xyz * 2.0 - 1.0;
    vec3 tangent = normalize(random_vec - normal * dot(random_vec, normal));
    vec3 bitangent = cross(normal, tangent);
    mat3 TBN = mat3(tangent, bitangent, normal);

    float occlusion = 0.0;
    float occlusion = 0.0;
    int samples = ssaoKernelSize;
    for (int i = 0; i < 32; ++i) {
        if (i >= samples) { break; }
        vec3 sample_vec = TBN * ssaoKernel[i];
        vec3 sample_pos = pos_view + sample_vec * 32.0;

        vec4 sample_proj = projectionMatrix * vec4(sample_pos, 1.0);
        sample_proj.xyz /= sample_proj.w;
        vec2 sample_uv = sample_proj.xy * 0.5 + 0.5;
        if (sample_uv.x < 0.0 || sample_uv.x > 1.0 || sample_uv.y < 0.0 || sample_uv.y > 1.0) {
            continue;
        }

        float sample_depth = texture(depthTex, sample_uv).r;
        float view_sample = reconstruct_view_position(sample_uv, sample_depth).z;
        float range_check = smoothstep(0.0, 1.0, 32.0 * 0.5 / max(abs(pos_view.z - view_sample), 0.001));
        if (linearize_depth(sample_depth) >= linearize_depth(sample_proj.z * 0.5 + 0.5)) {
            occlusion += range_check;
        }
    }
    occlusion = 1.0 - (occlusion / max(float(samples), 1.0));
    return clamp(occlusion, 0.1, 1.0);
}

vec3 sample_bloom(vec2 uv, vec2 texel) {
    vec3 color = vec3(0.0);
    float kernel[5] = float[](0.204164, 0.304005, 0.093913, 0.010381, 0.000783);
    for (int i = -4; i <= 4; ++i) {
        float weight = kernel[abs(i)];
        color += texture(sceneTex, uv + texel * float(i)).rgb * weight;
    }
    return color;
}

vec3 tone_map(vec3 color) {
    const mat3 ACESInputMat = mat3(
        0.59719, 0.35458, 0.04823,
        0.07600, 0.90834, 0.01566,
        0.02840, 0.13383, 0.83777
    );
    const mat3 ACESOutputMat = mat3(
        1.60475, -0.53108, -0.07367,
        -0.10208,  1.10813, -0.00605,
        -0.00327, -0.07276,  1.07602
    );
    vec3 v = ACESInputMat * color;
    vec3 a = v * (v + vec3(0.0245786)) - vec3(0.000090537);
    vec3 b = v * (0.983729 * v + vec3(0.4329510)) + vec3(0.238081);
    return clamp(ACESOutputMat * (a / b), 0.0, 1.0);
}

void main() {
    vec3 hdr_color = texture(sceneTex, v_uv).rgb;
    float depth = texture(depthTex, v_uv).r;
    vec3 pos_view = reconstruct_view_position(v_uv, depth);
    vec3 normal = estimate_normal(pos_view);
    vec2 texel = 1.0 / vec2(textureSize(sceneTex, 0));

    float ao = compute_ssao(pos_view, normal);
    vec3 bloom = sample_bloom(v_uv, texel) * bloomStrength;

    hdr_color *= ao;
    hdr_color += bloom;
    hdr_color *= exposure;

    vec3 tone = tone_map(hdr_color);
    fragColor = vec4(tone, 1.0);
}
