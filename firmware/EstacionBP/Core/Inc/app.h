/*
 * app.h
 * Punto de entrada de la aplicación C++ desde main.c (código C de CubeMX).
 * main.c solo llama App_Init() antes del while(1) y App_Loop() dentro.
 */
#ifndef APP_H
#define APP_H

#ifdef __cplusplus
extern "C" {
#endif

void App_Init(void);
void App_Loop(void);

#ifdef __cplusplus
}

/* Acceso a los objetos de la aplicación desde otros módulos C++ */
#include "PCF8574.h"
#include "gpio_out.hpp"
#include "pwm.hpp"

PCF8574 *App_Pcf(uint8_t direccion);     /* nullptr si la dirección no es de un PCF8574 */
extern DigitalOutput salidas[];
extern PwmChannel pwm[];
#endif

#endif /* APP_H */
