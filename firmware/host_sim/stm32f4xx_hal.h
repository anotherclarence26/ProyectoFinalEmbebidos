/*
 * stm32f4xx_hal.h  (SOLO PARA PRUEBAS EN PC)
 *
 * HAL mínimo simulado para compilar los módulos reales del firmware
 * (app.cpp, usb_cmd.cpp, PCF8574.cpp, pwm.cpp, adc_acq.cpp, spectrum.cpp,
 * transport.cpp) en Linux/Windows y probar el protocolo contra la GUI
 * a través de un pseudo-terminal. No se usa en el microcontrolador.
 */
#ifndef HOST_STM32F4XX_HAL_H
#define HOST_STM32F4XX_HAL_H

#include <stdint.h>
#include <stddef.h>
#include <string.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef enum { HAL_OK = 0, HAL_ERROR, HAL_BUSY, HAL_TIMEOUT } HAL_StatusTypeDef;
#define UNUSED(x) ((void)(x))

/* ---- GPIO ---- */
typedef struct { uint32_t ODR; } GPIO_TypeDef;
extern GPIO_TypeDef hostGPIOA, hostGPIOB, hostGPIOC;
#define GPIOA (&hostGPIOA)
#define GPIOB (&hostGPIOB)
#define GPIOC (&hostGPIOC)
typedef enum { GPIO_PIN_RESET = 0, GPIO_PIN_SET } GPIO_PinState;
#define GPIO_PIN_1  0x0002u
#define GPIO_PIN_4  0x0010u
#define GPIO_PIN_5  0x0020u
#define GPIO_PIN_8  0x0100u
#define GPIO_PIN_12 0x1000u
#define GPIO_PIN_13 0x2000u
void HAL_GPIO_WritePin(GPIO_TypeDef *p, uint16_t pin, GPIO_PinState s);

/* ---- TIM ---- */
typedef struct { uint32_t CTRL1, PSC, ARR, CNT, CCTRL1, EGR, SR; } TIM_TypeDef;
extern TIM_TypeDef hostTIM1, hostTIM2, hostTIM3, hostTIM9, hostTIM10, hostTIM11;
#define TIM1 (&hostTIM1)
#define TIM2 (&hostTIM2)
#define TIM3 (&hostTIM3)
#define TIM9 (&hostTIM9)
#define TIM10 (&hostTIM10)
#define TIM11 (&hostTIM11)
typedef struct { TIM_TypeDef *Instance; } TIM_HandleTypeDef;
#define TIM_CHANNEL_1 0u
#define TIM_EGR_UG 1u
#define TIM_FLAG_UPDATE 1u
#define __HAL_TIM_SET_PRESCALER(h, v) ((h)->Instance->PSC = (v))
#define __HAL_TIM_SET_AUTORELOAD(h, v) ((h)->Instance->ARR = (v))
#define __HAL_TIM_GET_COUNTER(h) ((h)->Instance->CNT)
#define __HAL_TIM_SET_COUNTER(h, v) ((h)->Instance->CNT = (v))
#define __HAL_TIM_SET_COMPARE(h, c, v) ((h)->Instance->CCTRL1 = (v))
#define __HAL_TIM_CLEAR_FLAG(h, f) ((h)->Instance->SR = 0)
#define __HAL_TIM_ENABLE(h) ((h)->Instance->CTRL1 |= 1u)
#define __HAL_TIM_DISABLE(h) ((h)->Instance->CTRL1 &= ~1u)
HAL_StatusTypeDef HAL_TIM_PWM_Start(TIM_HandleTypeDef *h, uint32_t c);
HAL_StatusTypeDef HAL_TIM_PWM_Stop(TIM_HandleTypeDef *h, uint32_t c);
HAL_StatusTypeDef HAL_TIM_Base_Start(TIM_HandleTypeDef *h);
HAL_StatusTypeDef HAL_TIM_Base_Start_IT(TIM_HandleTypeDef *h);

/* ---- RCC ---- */
#define RCC_HCLK_DIV1 0u
#define RCC_HCLK_DIV2 1u
typedef struct { uint32_t APB1CLKDivider, APB2CLKDivider; } RCC_ClkInitTypeDef;
void HAL_RCC_GetClockConfig(RCC_ClkInitTypeDef *c, uint32_t *lat);
uint32_t HAL_RCC_GetPCLK1Freq(void);
uint32_t HAL_RCC_GetPCLK2Freq(void);

/* ---- I2C ---- */
typedef struct { int dummy; } I2C_HandleTypeDef;
HAL_StatusTypeDef HAL_I2C_Master_Transmit(I2C_HandleTypeDef *h, uint16_t a, uint8_t *d, uint16_t n, uint32_t t);
HAL_StatusTypeDef HAL_I2C_Master_Receive(I2C_HandleTypeDef *h, uint16_t a, uint8_t *d, uint16_t n, uint32_t t);
HAL_StatusTypeDef HAL_I2C_IsDeviceReady(I2C_HandleTypeDef *h, uint16_t a, uint32_t tr, uint32_t t);
HAL_StatusTypeDef HAL_I2C_Init(I2C_HandleTypeDef *h);
HAL_StatusTypeDef HAL_I2C_DeInit(I2C_HandleTypeDef *h);

/* ---- ADC ---- */
typedef struct { int id; } ADC_TypeDef;
extern ADC_TypeDef hostADC1;
#define ADC1 (&hostADC1)
typedef struct { ADC_TypeDef *Instance; uint32_t canal; } ADC_HandleTypeDef;
typedef struct { uint32_t Channel, Rank, SamplingTime; } ADC_ChannelConfTypeDef;
#define ADC_CHANNEL_1 1u
#define ADC_CHANNEL_4 4u
#define ADC_SAMPLETIME_56CYCLES 3u
HAL_StatusTypeDef HAL_ADC_ConfigChannel(ADC_HandleTypeDef *h, ADC_ChannelConfTypeDef *s);
HAL_StatusTypeDef HAL_ADC_Start(ADC_HandleTypeDef *h);
HAL_StatusTypeDef HAL_ADC_PollForConversion(ADC_HandleTypeDef *h, uint32_t t);
uint32_t HAL_ADC_GetValue(ADC_HandleTypeDef *h);
HAL_StatusTypeDef HAL_ADC_Start_DMA(ADC_HandleTypeDef *h, uint32_t *b, uint32_t n);

/* ---- UART ---- */
typedef struct { int id; } USART_TypeDef;
extern USART_TypeDef hostUSART2;
#define USART2 (&hostUSART2)
#define HAL_UART_STATE_READY 0x20u
typedef struct { USART_TypeDef *Instance; volatile uint32_t gState; } UART_HandleTypeDef;
HAL_StatusTypeDef HAL_UART_Transmit_IT(UART_HandleTypeDef *h, const uint8_t *d, uint16_t n);
HAL_StatusTypeDef HAL_UART_Receive_IT(UART_HandleTypeDef *h, uint8_t *d, uint16_t n);
#define __HAL_UART_CLEAR_OREFLAG(h) ((void)(h))

/* ---- Núcleo ---- */
uint32_t HAL_GetTick(void);
static inline void __disable_irq(void) {}
static inline void __enable_irq(void) {}

typedef struct { uint32_t DEMCR; } CoreDebug_Type;
typedef struct { uint32_t CTRL, CYCCNT; } DWT_Type;
extern CoreDebug_Type hostCoreDebug;
extern DWT_Type hostDWT;
#define CoreDebug (&hostCoreDebug)
#define DWT (&hostDWT)
#define CoreDebug_DEMCR_TRCENA_Msk 1u
#define DWT_CTRL_CYCCNTENA_Msk 1u

#ifdef __cplusplus
}
#endif

#endif
