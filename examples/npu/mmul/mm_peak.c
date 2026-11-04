/*
 * How fast can this core actually do int8 and fp32 multiply-accumulates?
 *
 *   mm_peak <N> <mode> <reps>
 *   mode: i8s i8v f32s f32v
 *
 * A pure streaming MAC loop: no matmul structure, no blocking, no reduction
 * inside the loop. This is the machine's ceiling, and it tells us whether a
 * disappointing matmul number is the kernel or the silicon.
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <time.h>

#ifdef USE_RVV
#include <riscv_vector.h>
#endif

static double now_ms(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec * 1000.0 + ts.tv_nsec / 1e6;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: %s <N> <mode> <reps>\n", argv[0]); return 2; }
    int N = atoi(argv[1]);
    const char *mode = argv[2];
    int reps = atoi(argv[3]);

    int8_t *a8 = aligned_alloc(64, N); int8_t *b8 = aligned_alloc(64, N);
    float *af = aligned_alloc(64, (size_t)N * 4), *bf = aligned_alloc(64, (size_t)N * 4);
    for (int i = 0; i < N; i++) { a8[i] = (int8_t)(i & 7); b8[i] = (int8_t)((i + 1) & 7); }
    for (int i = 0; i < N; i++) { af[i] = (float)(i & 7); bf[i] = (float)((i + 1) & 7); }

    int64_t sink = 0;
    double t0 = now_ms();

    if (!strcmp(mode, "i8s")) {
        int32_t acc = 0;
        for (int r = 0; r < reps; r++)
            for (int i = 0; i < N; i++) acc += (int32_t)a8[i] * b8[i];
        sink = acc;
    }
#ifdef USE_RVV
    else if (!strcmp(mode, "i8v")) {
        vint32m4_t acc = vmv_v_x_i32m4(0, vsetvl_e8m1(N));
        for (int r = 0; r < reps; r++)
            for (int i = 0; i < N; ) {
                size_t vl = vsetvl_e8m1(N - i);
                vint8m1_t va = vle8_v_i8m1(a8 + i, vl);
                vint8m1_t vb = vle8_v_i8m1(b8 + i, vl);
                vint16m2_t p = vwmul_vv_i16m2(va, vb, vl);
                acc = vwadd_wv_i32m4(acc, p, vl);
                i += vl;
            }
        int32_t tmp[64];
        vse32_v_i32m4(tmp, acc, vsetvl_e32m4(64));
        for (int i = 0; i < 64; i++) sink += tmp[i];
    }
#endif
    else if (!strcmp(mode, "f32s")) {
        float acc = 0;
        for (int r = 0; r < reps; r++)
            for (int i = 0; i < N; i++) acc += af[i] * bf[i];
        sink = (int64_t)acc;
    }
#ifdef USE_RVV
    else if (!strcmp(mode, "f32v")) {
        vfloat32m1_t acc = vfmv_v_f_f32m1(0.0f, vsetvl_e32m1(N));
        for (int r = 0; r < reps; r++)
            for (int i = 0; i < N; ) {
                size_t vl = vsetvl_e32m1(N - i);
                vfloat32m1_t va = vle32_v_f32m1(af + i, vl);
                vfloat32m1_t vb = vle32_v_f32m1(bf + i, vl);
                acc = vfmacc_vv_f32m1(acc, va, vb, vl);
                i += vl;
            }
        float tmp[32];
        vse32_v_f32m1(tmp, acc, vsetvl_e32m1(32));
        for (int i = 0; i < 32; i++) sink += (int64_t)tmp[i];
    }
#endif
    else { fprintf(stderr, "bad mode %s\n", mode); return 2; }

    double ms = now_ms() - t0;
    double macs = (double)N * reps;
    printf("mode=%-5s N=%d reps=%d ms=%.2f  MACs/s=%.3f G  (sink=%lld)\n",
           mode, N, reps, ms, macs / (ms / 1000.0) / 1e9, (long long)sink);
    return 0;
}
