// The little of HLSL that anemone_move.hlsl uses, for a C++ compiler: the preview, the mesh and the tests run the shader's own text.
#pragma once
#include <cmath>
struct float2 { float x, y; float2() : x(0), y(0) {} float2(float a, float b) : x(a), y(b) {} };
struct float3 {
	union { struct { float x, y, z; }; float2 xy; };
	float3() : x(0), y(0), z(0) {} float3(float a, float b, float c) : x(a), y(b), z(c) {} float3(float2 a, float c) : x(a.x), y(a.y), z(c) {}
	float3(const float3& o) : x(o.x), y(o.y), z(o.z) {} float3& operator=(const float3& o) { x = o.x; y = o.y; z = o.z; return *this; }
};
struct float4 { float x, y, z, w; float4() : x(0), y(0), z(0), w(0) {} float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} };
inline float2 operator+(float2 a, float2 b) { return float2(a.x + b.x, a.y + b.y); }
inline float2 operator-(float2 a, float2 b) { return float2(a.x - b.x, a.y - b.y); }
inline float2 operator*(float2 a, float s) { return float2(a.x * s, a.y * s); }
inline float2 operator*(float s, float2 a) { return a * s; }
inline float3 operator+(float3 a, float3 b) { return float3(a.x + b.x, a.y + b.y, a.z + b.z); }
inline float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
inline float3 operator*(float3 a, float s) { return float3(a.x * s, a.y * s, a.z * s); }
inline float3 operator*(float s, float3 a) { return a * s; }
inline float3& operator+=(float3& a, float3 b) { a = a + b; return a; }
inline float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
inline float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline float3 cross(float3 a, float3 b) { return float3(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
inline float3 normalize(float3 a) { return a * (1.0f / sqrtf(dot(a, a))); }
inline float asin(float a, int) { return asinf(a); }
inline float max(float a, float b) { return a > b ? a : b; }
inline float min(float a, float b) { return a < b ? a : b; }
inline float frac(float a) { return a - floorf(a); }
inline float abs(float a) { return fabsf(a); }
inline float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
inline float lerp(float a, float b, float t) { return a + (b - a) * t; }
inline float smoothstep(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3 - 2 * t); }
inline float clamp(float a, float lo, float hi) { return a < lo ? lo : a > hi ? hi : a; }
