// An HDR stream on an SDR screen, converted by us (owner, 25 Dec: left to itself the browser dulls it).
//
// The stream's SDR white is 203 nits, and below that an HDR picture is the SDR one. A browser that shows it on an SDR screen makes
// room for the highlights and pulls everything down: in Brave 159 a middle value of 0.62 came out as 0.47 to 0.50. The one way it
// hands over the true values is a WebGL texture asked for in display-p3 (0.60; a 2D canvas, or a texture in sRGB, is dulled too).
// What is brighter than white is cut off there: 2% of a sunlit picture, nothing at all once the room's dimming is on it.
//
// So: a canvas over the <video>, drawn from it at every presented frame. Never on an HDR screen: the TVs show the <video> itself.

const VERTEX = `#version 300 es
out vec2 at;
void main() {
  vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0;
  at = vec2(p.x, 1.0 - p.y);
  gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}`;
const FRAGMENT = `#version 300 es
precision highp float;
uniform sampler2D picture;
in vec2 at;
out vec4 colour;
const mat3 P3_TO_SRGB = mat3(1.224940, -0.042057, -0.019638, -0.224940, 1.042057, -0.078636, 0.0, 0.0, 1.098274);
vec3 light(vec3 c) { return mix(c / 12.92, pow((c + 0.055) / 1.055, vec3(2.4)), step(0.04045, c)); }
vec3 code(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }
void main() { colour = vec4(code(clamp(P3_TO_SRGB * light(texture(picture, at).rgb), 0.0, 1.0)), 1.0); }`;

export class SdrCanvas {
  readonly canvas = document.createElement("canvas");
  private gl: WebGL2RenderingContext | null = null;
  private hdrScreen = window.matchMedia("(dynamic-range: high)");
  private dead = false;

  constructor(private video: HTMLVideoElement) {
    this.canvas.style.cssText = video.style.cssText;
    this.canvas.style.display = "none";
    this.canvas.addEventListener("webglcontextlost", () => this.stop());
    video.after(this.canvas);
  }

  /** The frame the <video> has just presented. On an HDR screen (the window may be moved to one) the <video> itself is seen. */
  draw(): void {
    if (this.dead) return;
    const { video: v, canvas: c } = this;
    const wanted = !this.hdrScreen.matches;
    if (wanted && v.videoWidth) {
      try {
        const gl = (this.gl ??= this.open());
        if (c.width !== v.videoWidth || c.height !== v.videoHeight) {
          c.width = v.videoWidth;
          c.height = v.videoHeight;
          gl.viewport(0, 0, c.width, c.height);
        }
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, v);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      } catch {
        this.stop(); // the browser's own conversion, then
        return;
      }
    }
    const display = wanted ? "" : "none";
    if (c.style.display !== display) c.style.display = display;
  }

  private open(): WebGL2RenderingContext {
    const gl = this.canvas.getContext("webgl2", { alpha: false, antialias: false, depth: false });
    if (!gl || !("unpackColorSpace" in gl)) throw new Error("no webgl2 with colour spaces");
    const program = gl.createProgram()!;
    for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]] as const) {
      const shader = gl.createShader(type)!;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program) ?? "link");
    gl.useProgram(program);
    gl.unpackColorSpace = "display-p3";
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    for (const [name, value] of [
      [gl.TEXTURE_MIN_FILTER, gl.LINEAR],
      [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
      [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE],
      [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE],
    ])
      gl.texParameteri(gl.TEXTURE_2D, name, value);
    return gl;
  }

  private stop(): void {
    this.dead = true;
    this.canvas.style.display = "none";
  }

  destroy(): void {
    this.dead = true;
    this.canvas.remove();
    this.gl?.getExtension("WEBGL_lose_context")?.loseContext();
    this.gl = null;
  }
}
