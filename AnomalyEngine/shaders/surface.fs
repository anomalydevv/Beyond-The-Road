#version 330

in vec2 fragTexCoord;
in vec3 fragNormal;
in vec3 fragPosition;

out vec4 finalColor;

uniform sampler2D texture0;
uniform vec4 colDiffuse;

uniform vec3 u_camera;
uniform vec3 u_sun;
uniform vec3 u_sunColor;
uniform vec3 u_skyColor;
uniform vec3 u_groundColor;
uniform vec3 u_fogColor;
uniform float u_fogDensity;

void main()
{
    vec3 normal = normalize(fragNormal);
    vec3 lightDir = normalize(-u_sun);
    vec3 viewDir = normalize(u_camera - fragPosition);
    vec3 halfDir = normalize(lightDir + viewDir);

    float diffuse = max(dot(normal, lightDir), 0.0);
    float specular = pow(max(dot(normal, halfDir), 0.0), 48.0);
    float rim = pow(1.0 - max(dot(normal, viewDir), 0.0), 3.0);

    vec3 hemi = mix(u_groundColor, u_skyColor, normal.y * 0.5 + 0.5);
    vec4 texel = texture(texture0, fragTexCoord);
    vec3 albedo = (colDiffuse * texel).rgb;

    vec3 lit = albedo * (hemi + u_sunColor * diffuse);
    lit += u_sunColor * specular * 0.35;
    lit += rim * vec3(0.25, 0.30, 0.40) * 0.6;

    float dist = length(u_camera - fragPosition);
    float fog = 1.0 - exp(-u_fogDensity * dist * dist);
    lit = mix(lit, u_fogColor, clamp(fog, 0.0, 1.0));

    finalColor = vec4(lit, colDiffuse.a * texel.a);
}
