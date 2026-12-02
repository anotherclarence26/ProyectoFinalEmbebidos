/*
 * spectrum.hpp  (módulo spectrum – FFT en el STM32 con CMSIS-DSP, bonificación)
 *
 * Pasos (iguales a los de la GUI para poder comparar):
 *   1) cuentas -> voltios
 *   2) quitar componente DC (restar el promedio)
 *   3) ventana de Hann  w[n] = 0,5(1 - cos(2*pi*n/(N-1)))
 *   4) arm_rfft_fast_f32 (FFT real, N potencia de 2)
 *   5) |X[k]| con arm_cmplx_mag_f32 y búsqueda del pico (k = 1..N/2-1)
 *   6) interpolación parabólica del pico y corrección de amplitud
 *      A = 2|X[k]| / sum(w)   (amplitud de pico de la senoide, en V)
 */
#ifndef SPECTRUM_HPP
#define SPECTRUM_HPP

#include <stdint.h>

struct SpectrumResult {
    float fPico;      /* Hz  */
    float amplitud;   /* V (pico) */
    float df;         /* resolución fs/N */
    float fMax;       /* fs/2 (Nyquist) */
    uint32_t kPico;   /* índice del bin */
    uint32_t ciclos;  /* ciclos de CPU que tomó el cálculo */
};

bool Spectrum_Compute(const uint16_t *raw, uint16_t n, float fs, SpectrumResult &r);

#endif /* SPECTRUM_HPP */
