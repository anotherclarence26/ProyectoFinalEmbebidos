/*
 * gpio_out.hpp  (módulo gpio_out)
 * Salida digital con soporte para lógica activa en bajo (LED de PC13).
 */
#ifndef GPIO_OUT_HPP
#define GPIO_OUT_HPP

#include "main.h"

class DigitalOutput {
public:
    DigitalOutput(GPIO_TypeDef *port, uint16_t pin, bool activoBajo)
        : port(port), pin(pin), activoBajo(activoBajo) {}

    void set(bool on) {
        estado = on;
        GPIO_PinState nivel = (on != activoBajo) ? GPIO_PIN_SET : GPIO_PIN_RESET;
        HAL_GPIO_WritePin(port, pin, nivel);
    }
    void on()     { set(true); }
    void off()    { set(false); }
    void toggle() { set(!estado); }
    bool isOn() const { return estado; }   /* estado lógico (ON = carga activada) */

private:
    GPIO_TypeDef *port;
    uint16_t pin;
    bool activoBajo;
    bool estado = false;
};

#endif /* GPIO_OUT_HPP */
