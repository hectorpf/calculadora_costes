// Cristal de liquid-glass (https://github.com/bilalgursen/liquid-glass).
// Copyright (c) 2026 Bilal Abdullah Gürşen. Licencia MIT, texto completo en LICENSE.
// Adaptado de engine.ts (WebGL2) a OpenGL 3.3 para BJC Gestión. Conserva la óptica, los brillos y
// las sombras de los botones y de la lente. Se han quitado las gotas, las uniones y los reflejos.
// Medidas en unidades de diseño (una lente mide 120 de alto) salvo las que indican px.
uniform vec2 uSize;        // Imagen de fondo completa, px de pantalla.
uniform vec2 uOrigin;      // Esquina superior izquierda de lo que se dibuja, px de pantalla.
uniform float uWindow;     // Alto de lo que se dibuja, px de pantalla.
uniform vec2 uCenter, uHalf;
uniform float uUnit;       // px de pantalla por unidad.
uniform float uRadius, uBevel;
uniform vec4 uBend;        // Refracción, aumento, separación de colores, cobertura del tinte.
uniform vec3 uBlur;        // Desenfoque en el centro, en el borde y corrección por densidad.
uniform vec3 uShadow;      // Fuerza, suavidad y caída.
uniform float uStrength;   // 0 = plano, 1 = cristal con toda su luz.
uniform vec3 uColor;
uniform vec4 uLight;       // Luz de la pulsación: centro, radio y fuerza.
uniform sampler2D uBack, uFront;
out vec4 outColor;

float roundRect(vec2 p, vec2 b, float r) {
  vec2 q = abs(p) - b + r;
  return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
}
float shape(vec2 p) { return roundRect(p, uHalf, uRadius); }
float dim(float k) { return pow(clamp(k, 0.0, 1.0), 1.0 / 2.2); }
// Sombras del cristal y bajo él en el azul de la marca: sobre blanco, el gris del original ensucia.
const vec3 SHADE = vec3(1.0, 0.8, 0.42);
const vec3 DROP = vec3(0.07, 0.14, 0.30);
vec3 dim(vec3 k) { return pow(clamp(k, 0.0, 1.0), vec3(1.0 / 2.2)); }
float height(vec2 p) {
  float t = pow(clamp(-shape(p) / uBevel, 0.0, 1.0), 1.0 / 1.4);
  return sqrt(1.0 - (1.0 - t) * (1.0 - t));
}
vec3 backdrop(vec2 d, float lod) {
  return textureLod(uBack, clamp(d * uUnit / uSize, vec2(0.0005), vec2(0.9995)), lod).rgb;
}

void main() {
  vec2 px = uOrigin + vec2(gl_FragCoord.x, uWindow - gl_FragCoord.y);
  vec2 local = px / uUnit - uCenter;
  float devicePx = 1.0 / uUnit;
  float dist = shape(local);
  float ny = local.y / uHalf.y;
  float nx = local.x / uHalf.x;

  // Sombra: una pegada al cristal y otra más amplia, apagadas antes del borde de la imagen.
  float vFade = smoothstep(-0.1, 0.9, ny) * 0.92 + 0.08;
  float near = 1.0 - smoothstep(-6.0, uShadow.y, shape(local - vec2(0.0, uShadow.z)));
  float far = 1.0 - smoothstep(-10.0, uShadow.y * 1.5, shape(local - vec2(0.0, uShadow.z * 1.6)));
  vec2 inner2 = min(px - uOrigin, vec2(1e5));
  float border = min(min(inner2.x, inner2.y), min(uSize.x - px.x, uOrigin.y + uWindow - px.y));
  float sh = clamp((near + far) * uShadow.x * vFade * smoothstep(-4.0, 14.0, dist), 0.0, 0.85) * smoothstep(0.0, 14.0, border);
  vec4 outside = vec4(DROP, 1.0) * (1.0 - dim(1.0 - sh));

  float aa = max(fwidth(dist), 1e-4);
  float mask = 1.0 - smoothstep(-aa, aa, dist);
  if (mask <= 0.0) {
    outColor = outside;
    return;
  }

  // Relieve del bisel.
  float e = 1.25;
  float h = height(local);
  vec2 grad = vec2(height(local + vec2(e, 0.0)) - h, height(local + vec2(0.0, e)) - h) / e;
  vec3 normal = normalize(vec3(-grad * 42.0, 1.0));
  float depth = clamp(1.0 - h, 0.0, 1.0);
  float edge = 1.0 - smoothstep(0.0, uBevel * 0.35, -dist);
  vec2 dir = normalize(vec2(shape(local + vec2(e, 0.0)) - dist, shape(local + vec2(0.0, e)) - dist) + 1e-6);

  // Refracción: aumenta el centro, dobla hacia dentro en el borde y separa un poco los colores.
  vec2 at = uCenter + local / (uBend.y * h + 1.0);
  vec2 bend = -dir * uBend.x * pow(edge, 1.6);
  float split = uBend.z * 0.35;
  float lod = max(mix(uBlur.x, uBlur.y, pow(edge, 1.3)) + uBlur.z, 0.0);
  vec3 glass = vec3(backdrop(at + bend * (1.0 + split), lod).r, backdrop(at + bend, lod).g,
                    backdrop(at + bend * (1.0 - split), lod).b);

  // Brillo superior y tinte.
  float top = (1.0 - smoothstep(-0.05, 0.75, ny)) * (1.0 - nx * 0.12) * 0.18 * uStrength + 0.02 * uStrength;
  glass *= dim(1.0 - SHADE * top);
  glass = mix(glass, uColor, uBend.w);

  // Sombreado interior.
  float up = clamp(-dir.y, 0.0, 1.0), down = clamp(dir.y, 0.0, 1.0);
  float right = clamp(dir.x, 0.0, 1.0), left = clamp(-dir.x, 0.0, 1.0);
  float inner = 0.1 * uStrength;
  float innerBand = smoothstep(uBevel * -0.19, uBevel * -0.024, dist);
  glass *= dim(1.0 - SHADE * innerBand * (up + left * 0.6 + right * 0.3 + down * 0.15) * inner * 2.2);
  float deepBand = smoothstep(uBevel * -0.73, uBevel * -0.13, dist);
  glass *= dim(1.0 - SHADE * deepBand * left * inner * 2.0);
  float hx = (dist + uBevel * 0.45) / (uBevel * 0.26);
  glass *= dim(1.0 - SHADE * exp(-hx * hx) * (right * 0.9 + up * 0.5 + left * 0.4 + down * 0.3) * inner * 1.5);

  // Luz del borde.
  float fresnel = pow(clamp(1.0 - normal.z, 0.0, 1.0), 6.0);
  float rimW = max(devicePx * 1.1, 1.0);
  float rimLine = 1.0 - smoothstep(0.0, rimW * 1.6, abs(dist + rimW * 1.8));
  float fall = exp(-(local.y / 30.0) * (local.y / 30.0));
  float studio = right * right * fall * 0.9 + down * down * 0.2 + left * left * 0.55;
  vec3 rimColor = mix(vec3(1.0), vec3(0.6), left * 0.85);
  glass += rimColor * (rimLine * studio * 0.55 * uStrength + fresnel * right * 0.02 * uStrength);

  // Luz de la pulsación y reflejo cálido del borde inferior.
  float white = uLight.w * max(1.0 - length(local - uLight.xy) / max(uLight.z, 1e-3), 0.0);
  glass = mix(glass, vec3(1.0), clamp(white, 0.0, 1.0));
  glass += vec3(1.0, 0.92, 0.86) * smoothstep(0.72, 0.98, depth) * down * 0.08 * uStrength;

  vec4 color = mix(outside, vec4(clamp(glass, 0.0, 1.0), 1.0), mask);
  // Los rótulos de la opción elegida aparecen cuando la lente se posa.
  vec4 label = texture(uFront, clamp(px / uSize, vec2(0.0), vec2(1.0)));
  label = vec4(label.rgb * label.a, label.a) * mask * smoothstep(0.3, 1.0, uBend.w);
  outColor = label + color * (1.0 - label.a);
}
