/*
 * pwm.hpp  (módulo pwm)
 *
 * Canal PWM sobre un temporizador del STM32. La frecuencia se obtiene
 * calculando PSC y ARR:  f = f_tim / ((PSC+1)(ARR+1))
 * y el ciclo de trabajo con CCR:  D = CCR / (ARR+1).
 * Se elige el PSC más pequeño posible para maximizar la resolución.
 */
#ifndef PWM_HPP
#define PWM_HPP

#include "main.h"

class PwmChannel {
public:
    PwmChannel(TIM_HandleTypeDef &htim, uint32_t canal, bool timer32bits)
        : htim(htim), canal(canal), timer32(timer32bits) {}

    void begin(float frecHz, float dutyPct);
    bool setFrequency(float hz);          /* false si está fuera de rango  */
    bool setDuty(float pct);              /* 0..100 %                       */
    void enable(bool en);

    float frequency() const { return frecReal; }
    float duty() const { return dutyPct; }
    bool  enabled() const { return activo; }
    uint32_t arr() const { return arrActual; }
    uint32_t psc() const { return pscActual; }

    static uint32_t timerClock(TIM_TypeDef *tim);

private:
    void applyDuty();
    TIM_HandleTypeDef &htim;
    uint32_t canal;
    bool timer32;
    float frecReal = 0.0f;
    float dutyPct = 0.0f;
    bool activo = false;
    uint32_t arrActual = 0;
    uint32_t pscActual = 0;
};

#endif /* PWM_HPP */
