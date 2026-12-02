/*
 * fmt.hpp
 * Conversión de float a texto con N decimales SIN usar printf("%f").
 * newlib-nano (la librería por defecto de STM32CubeIDE) no imprime
 * floats a menos que se active -u _printf_float; así el proyecto
 * compila y funciona sin cambiar opciones del enlazador.
 *
 * Uso:  transport.printf("OK %s\n", Fx(volts, 3).s);
 */
#ifndef FMT_HPP
#define FMT_HPP

#include <stdint.h>
#include <stdio.h>

struct Fx {
    char s[24];
    Fx(float v, int dec) {
        static const uint32_t p10[] = {1, 10, 100, 1000, 10000, 100000};
        if (dec < 0) dec = 0;
        if (dec > 5) dec = 5;
        bool neg = v < 0.0f;
        double a = neg ? -(double)v : (double)v;
        uint64_t esc = (uint64_t)(a * p10[dec] + 0.5);
        uint32_t ent = (uint32_t)(esc / p10[dec]);
        uint32_t fra = (uint32_t)(esc % p10[dec]);
        if (dec == 0) snprintf(s, sizeof(s), "%s%lu", neg ? "-" : "", (unsigned long)ent);
        else snprintf(s, sizeof(s), "%s%lu.%0*lu", neg ? "-" : "", (unsigned long)ent, dec, (unsigned long)fra);
    }
};

#endif /* FMT_HPP */
