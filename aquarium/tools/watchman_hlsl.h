// What fish_move, pistol_move and burrow_move use of HLSL beyond anemone_hlsl.h, for a C++ compiler.
#pragma once
#include "anemone_hlsl.h"
#define PI 3.14159265358979f
inline float4 make4(float3 a, float w) { return float4(a.x, a.y, a.z, w); }
inline float3 operator-(float a, float3 b) { return float3(a - b.x, a - b.y, a - b.z); }
inline float3 operator+(float3 a, float b) { return float3(a.x + b, a.y + b, a.z + b); }
inline float3 operator*(float3 a, float3 b) { return float3(a.x * b.x, a.y * b.y, a.z * b.z); }
inline float3 operator/(float3 a, float s) { return a * (1.0f / s); }
inline float2 operator/(float2 a, float s) { return a * (1.0f / s); }
inline float2& operator+=(float2& a, float2 b) { a = a + b; return a; }
inline float3 clamp(float3 a, float lo, float hi) { return float3(clamp(a.x, lo, hi), clamp(a.y, lo, hi), clamp(a.z, lo, hi)); }
inline float3 sin(float3 a) { return float3(sinf(a.x), sinf(a.y), sinf(a.z)); }
inline float sign(float a) { return a > 0 ? 1.f : a < 0 ? -1.f : 0.f; }
inline float length(float3 a) { return sqrtf(dot(a, a)); }
inline void sincos(float a, float& s, float& c) { s = sinf(a); c = cosf(a); }
