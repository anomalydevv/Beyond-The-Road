#version 330

in vec2 fragTexCoord;
in vec3 fragNormal;
in vec3 fragPosition;

out vec4 finalColor;

uniform sampler2D texture0; // albedo
uniform sampler2D texture1; // normal
uniform vec4 colDiffuse;

uniform vec3 u_camera;
uniform vec3 u_sun;
uniform vec3 u_sunColor;
uniform vec3 u_skyColor;
uniform vec3 u_groundColor;
uniform vec3 u_fogColor;
uniform float u_fogDensity;
uniform float u_metallic;
uniform float u_roughness;
uniform float u_normalStrength;
uniform float u_useNormal;

vec3 applyNormalMap(vec2 uv, vec3 baseNormal, vec3 worldPos)
{
    vec3 dp1 = dFdx(worldPos);
    vec3 dp2 = dFdy(worldPos);
    vec2 duv1 = dFdx(uv);
    vec2 duv2 = dFdy(uv);

    vec3 tangent = dp1 * duv2.y - dp2 * duv1.y;
    vec3 bitangent = dp2 * duv1.x - dp1 * duv2.x;
    tangent = normalize(tangent - baseNormal * dot(baseNormal, tangent));
    bitangent = normalize(bitangent - baseNormal * dot(baseNormal, bitangent));

    vec3 sampled = texture(texture1, uv).rgb * 2.0 - 1.0;
    sampled.xy *= u_normalStrength;
    return normalize(mat3(tangent, bitangent, baseNormal) * sampled);
}

void main()
{
    vec3 normal = normalize(fragNormal);
    if (u_useNormal > 0.5) normal = applyNormalMap(fragTexCoord, normal, fragPosition);

    vec3 lightDir = normalize(-u_sun);
    vec3 viewDir = normalize(u_camera - fragPosition);
    vec3 halfDir = normalize(lightDir + viewDir);

    vec4 texel = texture(texture0, fragTexCoord);
    vec3 albedo = (colDiffuse * texel).rgb;

    float metallic = clamp(u_metallic, 0.0, 1.0);
    float roughness = clamp(u_roughness, 0.08, 1.0);

    float ndl = max(dot(normal, lightDir), 0.0);
    float ndv = max(dot(normal, viewDir), 0.0);
    float specPower = mix(120.0, 8.0, roughness);
    float specular = pow(max(dot(normal, halfDir), 0.0), specPower) * (1.0 - roughness);

    vec3 f0 = mix(vec3(0.04), albedo, metallic);
    vec3 hemi = mix(u_groundColor, u_skyColor, normal.y * 0.5 + 0.5);

    vec3 diffuseColor = albedo * (1.0 - metallic) * (hemi + u_sunColor * ndl);
    vec3 specColor = f0 * specular * u_sunColor;
    vec3 environment = albedo * mix(u_groundColor, u_skyColor, ndv) * metallic * 1.4;
    float fresnel = pow(1.0 - ndv, 3.0);
    vec3 color = diffuseColor + specColor + environment + f0 * fresnel * 0.4;

    float dist = length(u_camera - fragPosition);
    float fog = 1.0 - exp(-u_fogDensity * dist * dist);
    color = mix(color, u_fogColor, clamp(fog, 0.0, 1.0));

    finalColor = vec4(color, colDiffuse.a * texel.a);
}
