"""Candidate upscalers, all RGBA8 -> RGBA8."""
from stream_service.plugins._lib.cuda import HELPERS
SHARP = r"""
__device__ __forceinline__ float up_cr(float x) { x = fabsf(x);
    return x < 1.f ? (1.5f * x - 2.5f) * x * x + 1.f : x < 2.f ? ((-0.5f * x + 2.5f) * x - 4.f) * x + 2.f : 0.f; }
__device__ __forceinline__ float up_bs(float x) { x = fabsf(x);
    return x < 1.f ? (0.5f * x - 1.f) * x * x + 2.f / 3.f : x < 2.f ? (2.f - x) * (2.f - x) * (2.f - x) / 6.f : 0.f; }
__device__ float4 sharp_up(const uchar4* __restrict__ img, float fx, float fy, const int W, const int H, const float s, const float slackk) {
    fx -= 0.5f; fy -= 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy);
    const float tx = fx - x0, ty = fy - y0;
    float ax[4], ay[4];
    for (int i = 0; i < 4; ++i) {
        const float dx = i - 1 - tx, dy = i - 1 - ty;
        ax[i] = up_cr(dx); ay[i] = up_cr(dy);
    }
    float bx[4], by[4];
    for (int i = 0; i < 4; ++i) { bx[i] = up_bs(i - 1 - tx); by[i] = up_bs(i - 1 - ty); }
    float3 c = make_float3(0.f, 0.f, 0.f), lo = make_float3(255.f, 255.f, 255.f), hi = c; float b = 0.f;
    for (int j = 0; j < 4; ++j) {
        const uchar4* row = img + min(max(y0 - 1 + j, 0), H - 1) * W;
        for (int i = 0; i < 4; ++i) {
            const uchar4 p = row[min(max(x0 - 1 + i, 0), W - 1)];
            const float w = ax[i] * ay[j];
            c.x += w * p.x; c.y += w * p.y; c.z += w * p.z;
            b += bx[i] * by[j] * (0.2126f * p.x + 0.7152f * p.y + 0.0722f * p.z);
            if ((i == 1 || i == 2) && (j == 1 || j == 2)) {
                lo.x = fminf(lo.x, p.x); lo.y = fminf(lo.y, p.y); lo.z = fminf(lo.z, p.z);
                hi.x = fmaxf(hi.x, p.x); hi.y = fmaxf(hi.y, p.y); hi.z = fmaxf(hi.z, p.z);
            }
        }
    }
    const float d = s * (0.2126f * c.x + 0.7152f * c.y + 0.0722f * c.z - b);
    const float ex = slackk * (hi.x - lo.x), ey = slackk * (hi.y - lo.y), ez = slackk * (hi.z - lo.z);
    return make_float4(fminf(fmaxf(c.x + d, lo.x - ex), hi.x + ex), fminf(fmaxf(c.y + d, lo.y - ey), hi.y + ey),
                       fminf(fmaxf(c.z + d, lo.z - ez), hi.z + ez), 255.f);
}
"""
SRC = HELPERS + SHARP + r"""
extern "C" __global__ void k_bil(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H, const float s, const float sl) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    dst[y * W + x] = pack(bilin(src, (x + 0.5f) * w / W, (y + 0.5f) * h / H, w, h)); }
extern "C" __global__ void k_cub(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H, const float s, const float sl) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    dst[y * W + x] = pack(sharp_up(src, (x + 0.5f) * w / W, (y + 0.5f) * h / H, w, h, s, sl)); }
// FSR 1 EASU (AMD, MIT), 12 taps along the edge's own direction
__device__ __forceinline__ float lm(const uchar4 p) { return (0.5f * p.x + p.y + 0.5f * p.z) / 255.f; }
__device__ __forceinline__ void eset(float& dx, float& dy, float& len, float w, float a, float b, float c, float d, float e) {
    float dc = d - c, cb = c - b, lx = fmaxf(fabsf(dc), fabsf(cb)); float dirx = d - b; dx += dirx * w;
    lx = lx > 1e-6f ? clamp01(fabsf(dirx) / lx) : 0.f; len += lx * lx * w;
    float ec = e - c, ca = c - a, ly = fmaxf(fabsf(ec), fabsf(ca)); float diry = e - a; dy += diry * w;
    ly = ly > 1e-6f ? clamp01(fabsf(diry) / ly) : 0.f; len += ly * ly * w; }
extern "C" __global__ void k_easu(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H, const float s, const float sl) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float fx = (x + 0.5f) * w / W - 0.5f, fy = (y + 0.5f) * h / H - 0.5f;
    const int x0 = (int)floorf(fx), y0 = (int)floorf(fy); const float px = fx - x0, py = fy - y0;
    uchar4 t[4][4]; float l[4][4];
    for (int j = 0; j < 4; ++j) for (int i = 0; i < 4; ++i) {
        t[j][i] = src[min(max(y0 - 1 + j, 0), h - 1) * w + min(max(x0 - 1 + i, 0), w - 1)]; l[j][i] = lm(t[j][i]); }
    float dx = 0, dy = 0, len = 0;
    eset(dx, dy, len, (1 - px) * (1 - py), l[0][1], l[1][0], l[1][1], l[1][2], l[2][1]);
    eset(dx, dy, len, px * (1 - py), l[0][2], l[1][1], l[1][2], l[1][3], l[2][2]);
    eset(dx, dy, len, (1 - px) * py, l[1][1], l[2][0], l[2][1], l[2][2], l[3][1]);
    eset(dx, dy, len, px * py, l[1][2], l[2][1], l[2][2], l[2][3], l[3][2]);
    float r = dx * dx + dy * dy; if (r < 1.f / 32768.f) { dx = 1; dy = 0; } else { r = 1.f / sqrtf(r); dx *= r; dy *= r; }
    len *= 0.5f; len *= len;
    const float st = 1.f / fmaxf(fabsf(dx), fabsf(dy)), l2x = 1 + (st - 1) * len, l2y = 1 - 0.5f * len;
    const float lob = 0.5f + (0.25f - 0.04f - 0.5f) * len, clp = 1.f / lob;
    float cx = 0, cy = 0, cz = 0, cw = 0;
    for (int j = 0; j < 4; ++j) for (int i = 0; i < 4; ++i) {
        if ((i == 0 || i == 3) && (j == 0 || j == 3)) continue;
        const float ox = i - 1 - px, oy = j - 1 - py;
        const float vx = (ox * dx + oy * dy) * l2x, vy = (ox * -dy + oy * dx) * l2y;
        const float d2 = fminf(vx * vx + vy * vy, clp);
        float wb = 0.4f * d2 - 1, wa = lob * d2 - 1; wb *= wb; wa *= wa; wb = 1.5625f * wb - 0.5625f; const float q = wb * wa;
        cx += q * t[j][i].x; cy += q * t[j][i].y; cz += q * t[j][i].z; cw += q; }
    float3 lo = make_float3(255, 255, 255), hi = make_float3(0, 0, 0);
    for (int j = 1; j < 3; ++j) for (int i = 1; i < 3; ++i) { const uchar4 p = t[j][i];
        lo.x = fminf(lo.x, p.x); lo.y = fminf(lo.y, p.y); lo.z = fminf(lo.z, p.z); hi.x = fmaxf(hi.x, p.x); hi.y = fmaxf(hi.y, p.y); hi.z = fmaxf(hi.z, p.z); }
    dst[y * W + x] = pack(make_float4(fminf(fmaxf(cx / cw, lo.x), hi.x), fminf(fmaxf(cy / cw, lo.y), hi.y), fminf(fmaxf(cz / cw, lo.z), hi.z), 255.f)); }
// FSR 1 RCAS, at the output's size
extern "C" __global__ void k_rcas(const uchar4* __restrict__ src, uchar4* __restrict__ dst, const int w, const int h, const int W, const int H, const float s, const float sl) {
    const int x = blockIdx.x * blockDim.x + threadIdx.x, y = blockIdx.y * blockDim.y + threadIdx.y;
    if (x >= W || y >= H) return;
    const float k = 1.f / 255.f; const float4 B = ld(src, x, y - 1, W, H), D = ld(src, x - 1, y, W, H), E = ld(src, x, y, W, H), F = ld(src, x + 1, y, W, H), G = ld(src, x, y + 1, W, H);
    float lobe = -1.f; const float b[3] = {B.x * k, B.y * k, B.z * k}, d[3] = {D.x * k, D.y * k, D.z * k}, e[3] = {E.x * k, E.y * k, E.z * k}, f[3] = {F.x * k, F.y * k, F.z * k}, g[3] = {G.x * k, G.y * k, G.z * k};
    for (int i = 0; i < 3; ++i) { const float mn = fminf(fminf(b[i], d[i]), fminf(f[i], g[i])), mx = fmaxf(fmaxf(b[i], d[i]), fmaxf(f[i], g[i]));
        const float a = -mn / fmaxf(4.f * mx, 1e-4f), c = (1.f - mx) / fminf(4.f * mn - 4.f, -1e-4f); lobe = fmaxf(lobe, fmaxf(a, c)); }
    lobe = fmaxf(-(0.25f - 1.f / 16.f), fminf(lobe, 0.f)) * s; const float rc = 255.f / (4.f * lobe + 1.f);
    dst[y * W + x] = pack(make_float4((lobe * (b[0] + d[0] + f[0] + g[0]) + e[0]) * rc, (lobe * (b[1] + d[1] + f[1] + g[1]) + e[1]) * rc, (lobe * (b[2] + d[2] + f[2] + g[2]) + e[2]) * rc, 255.f)); }
"""
