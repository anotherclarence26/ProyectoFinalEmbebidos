/*
 * adc_acq.hpp  (módulo adc_acq)
 *
 * Adquisición de 2 canales del ADC1 a frecuencia de muestreo FIJA:
 *   TIM3 (TRGO = update) dispara cada conversión del grupo regular
 *   (modo scan: IN1 -> IN4) y el DMA2 Stream0 copia los resultados a un
 *   búfer circular. Las interrupciones de mitad/fin de DMA procesan
 *   cada mitad mientras la otra se está llenando (doble búfer).
 *
 *   fs = f_TIM3 / ((PSC+1)(ARR+1))   -> constante y conocida (requisito FFT)
 *
 * Servicios:
 *   - último valor de cada canal (ADC RD)
 *   - promedio desde la última consulta (ADC STREAM, actúa como filtro)
 *   - captura de un bloque de N muestras de un canal (ADC BLOCK / FFT)
 */
#ifndef ADC_ACQ_HPP
#define ADC_ACQ_HPP

#include "main.h"
#include "app_config.h"

class AdcAcquisition {
public:
    enum class Bloque : uint8_t { Libre, Capturando, Listo };

    void begin(ADC_HandleTypeDef *hadc, TIM_HandleTypeDef *htimTrigger);
    bool setFs(float hz);                 /* false si está fuera de rango */
    float fs() const { return fsReal; }

    uint16_t latest(uint8_t ch) const { return ultimo[ch]; }
    bool takeAverage(uint8_t ch, uint16_t &prom);   /* false si no hubo muestras */

    bool startBlock(uint8_t ch, uint16_t n);
    Bloque blockState() const { return estadoBloque; }
    const uint16_t *blockData() const { return bloque; }
    uint16_t blockSize() const { return nBloque; }
    uint8_t blockChannel() const { return chBloque; }
    void releaseBlock() { estadoBloque = Bloque::Libre; }

    static float toVolts(uint16_t raw) { return (float)raw * (ADC_VREF / ADC_FULL_SCALE); }

    /* Llamadas desde interrupciones */
    void onDmaHalf();
    void onDmaFull();
    void onTimerTick();                   /* solo modo simulación (sin DMA) */

private:
    void pushPair(uint16_t a, uint16_t b);
    ADC_HandleTypeDef *hadc = nullptr;
    TIM_HandleTypeDef *htim = nullptr;
    float fsReal = 0.0f;

    uint16_t dmaBuf[2u * 2u * ADC_DMA_PARES];   /* 2 mitades x 2 canales */
    volatile uint16_t ultimo[ADC_NUM_CANALES] = {0, 0};
    volatile uint32_t suma[ADC_NUM_CANALES] = {0, 0};
    volatile uint32_t cuenta[ADC_NUM_CANALES] = {0, 0};

    uint16_t bloque[ADC_BLOCK_MAX];
    volatile uint16_t idxBloque = 0;
    volatile uint16_t nBloque = 0;
    volatile uint8_t chBloque = 0;
    volatile uint16_t descartar = 0;   /* muestras a descartar (tomadas con la fs anterior) */
    volatile Bloque estadoBloque = Bloque::Libre;
};

extern AdcAcquisition adcAcq;

#endif /* ADC_ACQ_HPP */
