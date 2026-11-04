/*
 * Blocked matrix multiply on the C906, for comparison against the NPU.
 *
 *   mm_cpu <N> <mode> <A.bin> <B.bin> <C.bin> [iters]
 *
 *   mode: i8s  int8,  scalar
 *         i8v  int8,  RVV 0.7.1 intrinsics
 *         bfs  bf16 stored, fp32 compute, scalar
 *         bfv  bf16 stored, fp32 compute, RVV 0.7.1 intrinsics
 *
 * The bf16 modes widen bf16 -> fp32 once up front, do a blocked fp32 matmul,
 * and narrow to bf16 on write (round-half-to-even). That is the honest cost of
 * running bf16 on a core that has no bf16 type.
 *
 * Must be built with the Xuantie toolchain for the RVV modes:
 *   riscv64-unknown-linux-gnu-gcc -march=rv64imafdcv0p7 -mabi=lp64d -O3
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

#ifdef USE_RVV
#include <riscv_vector.h>
#endif

#define BS 64          /* blocking for 64 KB L1 / 128 KB L2 */

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

static void *xalloc(size_t n) {
    void *p = aligned_alloc(64, (n + 63) & ~(size_t)63);
    if (!p) { fprintf(stderr, "alloc failed\n"); exit(1); }
    return p;
}

static uint16_t f32_to_bf16(float f) {
    uint32_t i;
    memcpy(&i, &f, 4);
    uint32_t lsb = (i >> 16) & 1;
    i += 0x7FFF + lsb;
    if ((i & 0x7F800000) == 0x7F800000) i = 0x7F7F0000;  /* saturate, per HW */
    return (uint16_t)(i >> 16);
}

static float bf16_to_f32(uint16_t b) {
    uint32_t i = ((uint32_t)b) << 16;
    float f;
    memcpy(&f, &i, 4);
    return f;
}

/* ---------------- int8, scalar, 4x4 register blocking ---------------- */
#define MR 4
#define NR 4

static void mm_i8_scalar(int N, const int8_t *A, const int8_t *B, int32_t *C) {
    for (int i0 = 0; i0 < N; i0 += MR)
      for (int j0 = 0; j0 < N; j0 += NR) {
        int32_t acc[MR][NR];
        for (int r = 0; r < MR; r++)
            for (int c = 0; c < NR; c++) acc[r][c] = 0;
        for (int k = 0; k < N; k++) {
            int32_t a[MR], b[NR];
            const int8_t *brow = B + (size_t)k * N;
            for (int r = 0; r < MR; r++) a[r] = A[(size_t)(i0 + r) * N + k];
            for (int c = 0; c < NR; c++) b[c] = brow[j0 + c];
            for (int r = 0; r < MR; r++)
                for (int c = 0; c < NR; c++) acc[r][c] += a[r] * b[c];
        }
        for (int r = 0; r < MR; r++)
            for (int c = 0; c < NR; c++) C[(size_t)(i0 + r) * N + j0 + c] = acc[r][c];
      }
}

/* ---------------- int8, RVV, blocked ---------------- */
#ifdef USE_RVV
static void mm_i8_rvv(int N, const int8_t *A, const int8_t *B, int32_t *C) {
    memset(C, 0, (size_t)N * N * sizeof(int32_t));
    for (int ii = 0; ii < N; ii += BS)
      for (int kk = 0; kk < N; kk += BS)
        for (int jj = 0; jj < N; jj += BS) {
            int imax = ii + BS < N ? ii + BS : N;
            int kmax = kk + BS < N ? kk + BS : N;
            int jmax = jj + BS < N ? jj + BS : N;
            for (int i = ii; i < imax; i++)
                for (int k = kk; k < kmax; k++) {
                    int8_t a = A[(size_t)i * N + k];
                    const int8_t *brow = B + (size_t)k * N;
                    int32_t *crow = C + (size_t)i * N;
                    for (int j = jj; j < jmax; ) {
                        size_t vl = vsetvl_e8m1(jmax - j);
                        vint8m1_t vb = vle8_v_i8m1(brow + j, vl);
                        vint16m2_t p = vwmul_vx_i16m2(vb, a, vl);
                        vint32m4_t c = vle32_v_i32m4(crow + j, vl);
                        c = vwadd_wv_i32m4(c, p, vl);
                        vse32_v_i32m4(crow + j, c, vl);
                        j += vl;
                    }
                }
        }
}
#endif

/* ---------------- fp32 (for bf16), scalar ---------------- */
static void mm_f32_scalar(int N, const float *A, const float *B, float *C) {
    memset(C, 0, (size_t)N * N * sizeof(float));
    for (int ii = 0; ii < N; ii += BS)
      for (int kk = 0; kk < N; kk += BS)
        for (int jj = 0; jj < N; jj += BS) {
            int imax = ii + BS < N ? ii + BS : N;
            int kmax = kk + BS < N ? kk + BS : N;
            int jmax = jj + BS < N ? jj + BS : N;
            for (int i = ii; i < imax; i++)
                for (int k = kk; k < kmax; k++) {
                    float a = A[(size_t)i * N + k];
                    const float *brow = B + (size_t)k * N;
                    float *crow = C + (size_t)i * N;
                    for (int j = jj; j < jmax; j++) crow[j] += a * brow[j];
                }
        }
}

/* ---------------- fp32 (for bf16), RVV ---------------- */
#ifdef USE_RVV
static void mm_f32_rvv(int N, const float *A, const float *B, float *C) {
    memset(C, 0, (size_t)N * N * sizeof(float));
    for (int ii = 0; ii < N; ii += BS)
      for (int kk = 0; kk < N; kk += BS)
        for (int jj = 0; jj < N; jj += BS) {
            int imax = ii + BS < N ? ii + BS : N;
            int kmax = kk + BS < N ? kk + BS : N;
            int jmax = jj + BS < N ? jj + BS : N;
            for (int i = ii; i < imax; i++)
                for (int k = kk; k < kmax; k++) {
                    float a = A[(size_t)i * N + k];
                    const float *brow = B + (size_t)k * N;
                    float *crow = C + (size_t)i * N;
                    for (int j = jj; j < jmax; ) {
                        size_t vl = vsetvl_e32m1(jmax - j);
                        vfloat32m1_t vb = vle32_v_f32m1(brow + j, vl);
                        vfloat32m1_t c = vle32_v_f32m1(crow + j, vl);
                        c = vfmacc_vf_f32m1(c, a, vb, vl);
                        vse32_v_f32m1(crow + j, c, vl);
                        j += vl;
                    }
                }
        }
}
#endif

int main(int argc, char **argv) {
    if (argc < 6) {
        fprintf(stderr, "usage: %s <N> <mode> <A.bin> <B.bin> <C.bin> [iters]\n", argv[0]);
        return 2;
    }
    int N = atoi(argv[1]);
    const char *mode = argv[2];
    int iters = argc > 6 ? atoi(argv[6]) : 1;
    size_t nn = (size_t)N * N;

    int is_i8 = (mode[0] == 'i');
    size_t in_esz = is_i8 ? 1 : 2;      /* int8 or bf16 on disk */
    size_t out_esz = is_i8 ? 4 : 2;     /* int32 or bf16 on disk */

    void *rawA = xalloc(nn * in_esz);
    void *rawB = xalloc(nn * in_esz);
    FILE *f = fopen(argv[3], "rb");
    if (!f || fread(rawA, in_esz, nn, f) != nn) { fprintf(stderr, "read A\n"); return 1; }
    fclose(f);
    f = fopen(argv[4], "rb");
    if (!f || fread(rawB, in_esz, nn, f) != nn) { fprintf(stderr, "read B\n"); return 1; }
    fclose(f);

    void *out = xalloc(nn * out_esz);
    double t0, t1;

    if (is_i8) {
        int32_t *C = out;
        if (!strcmp(mode, "i8s")) { t0 = now_ms(); mm_i8_scalar(N, rawA, rawB, C); t1 = now_ms(); }
#ifdef USE_RVV
        else if (!strcmp(mode, "i8v")) { t0 = now_ms(); mm_i8_rvv(N, rawA, rawB, C); t1 = now_ms(); }
#endif
        else { fprintf(stderr, "bad mode %s (rebuild with USE_RVV for vector modes)\n", mode); return 2; }
        (void)iters;
    } else {
        /* widen bf16 -> fp32 once, blocked fp32 matmul, narrow on write */
        float *Af = xalloc(nn * sizeof(float));
        float *Bf = xalloc(nn * sizeof(float));
        float *Cf = xalloc(nn * sizeof(float));
        const uint16_t *Ab = rawA, *Bb = rawB;
        for (size_t i = 0; i < nn; i++) { Af[i] = bf16_to_f32(Ab[i]); Bf[i] = bf16_to_f32(Bb[i]); }

        if (!strcmp(mode, "bfs")) { t0 = now_ms(); mm_f32_scalar(N, Af, Bf, Cf); t1 = now_ms(); }
#ifdef USE_RVV
        else if (!strcmp(mode, "bfv")) { t0 = now_ms(); mm_f32_rvv(N, Af, Bf, Cf); t1 = now_ms(); }
#endif
        else { fprintf(stderr, "bad mode %s\n", mode); return 2; }

        uint16_t *Co = out;
        for (size_t i = 0; i < nn; i++) Co[i] = f32_to_bf16(Cf[i]);
        (void)iters;
    }

    double ms = t1 - t0;
    double gflop = 2.0 * N * N * N / 1e9;
    printf("mode=%s N=%d ms=%.2f gflops=%.2f gops=%.2f\n",
           mode, N, ms, gflop / (ms / 1000.0), gflop / (ms / 1000.0));

    f = fopen(argv[5], "wb");
    if (!f || fwrite(out, out_esz, nn, f) != nn) { fprintf(stderr, "write C\n"); return 1; }
    fclose(f);
    return 0;
}
