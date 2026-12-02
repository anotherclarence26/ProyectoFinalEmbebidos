/*
 * spectrum.cpp  (módulo spectrum)
 */
#include "spectrum.hpp"
#include "app_config.h"
#include "main.h"

#if APP_USE_CMSIS_DSP
#include "arm_math.h"
#include <math.h>

static float32_t entrada[ADC_BLOCK_MAX];
static float32_t salida[ADC_BLOCK_MAX];
static float32_t magnitud[ADC_BLOCK_MAX / 2];

bool Spectrum_Compute(const uint16_t *raw, uint16_t n, float fs, SpectrumResult &r)
{
    if (n < 32 || n > ADC_BLOCK_MAX || (n & (n - 1)) != 0 || fs <= 0.0f) return false;

    /* Contador de ciclos (DWT) para reportar el costo del cálculo */
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;

    arm_rfft_fast_instance_f32 fft;
    if (arm_rfft_fast_init_f32(&fft, n) != ARM_MATH_SUCCESS) return false;

    /* 1) a voltios y 2) promedio */
    float32_t media = 0.0f;
    for (uint16_t i = 0; i < n; i++) {
        entrada[i] = (float32_t)raw[i] * (ADC_VREF / ADC_FULL_SCALE);
        media += entrada[i];
    }
    media /= (float32_t)n;

    /* 3) quitar DC + ventana de Hann */
    float32_t sumaVentana = 0.0f;
    const float32_t k2pi = 2.0f * PI / (float32_t)(n - 1);
    for (uint16_t i = 0; i < n; i++) {
        float32_t w = 0.5f * (1.0f - cosf(k2pi * (float32_t)i));
        sumaVentana += w;
        entrada[i] = (entrada[i] - media) * w;
    }

    /* 4) FFT real: salida = [Re0, Re(N/2), Re1, Im1, Re2, Im2, ...] */
    arm_rfft_fast_f32(&fft, entrada, salida, 0);

    /* 5) magnitudes de los bins 1..N/2-1 (el bin 0 es DC ~ 0) */
    const uint32_t mitad = n / 2u;
    magnitud[0] = 0.0f;
    arm_cmplx_mag_f32(&salida[2], &magnitud[1], mitad - 1u);

    float32_t maxVal;
    uint32_t k;
    arm_max_f32(&magnitud[1], mitad - 1u, &maxVal, &k);
    k += 1u;

    /* 6) interpolación parabólica alrededor del pico */
    float32_t delta = 0.0f;
    if (k > 1u && k < mitad - 1u) {
        float32_t a = magnitud[k - 1], b = magnitud[k], c = magnitud[k + 1];
        float32_t den = a - 2.0f * b + c;
        if (fabsf(den) > 1e-12f) delta = 0.5f * (a - c) / den;
    }

    r.df = fs / (float)n;
    r.fMax = fs / 2.0f;
    r.kPico = k;
    r.fPico = ((float)k + delta) * r.df;
    r.amplitud = 2.0f * maxVal / sumaVentana;
    r.ciclos = DWT->CYCCNT;
    return true;
}

#else
bool Spectrum_Compute(const uint16_t *, uint16_t, float, SpectrumResult &) { return false; }
#endif
