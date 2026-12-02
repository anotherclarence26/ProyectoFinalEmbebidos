/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.h
  * @brief          : Header for main.c file.
  *                   This file contains the common defines of the application.
  ******************************************************************************
  * Trabajo final Sistemas Embebidos - Estación de adquisición y control
  * STM32F411CEU6 Black Pill
  ******************************************************************************
  */
/* USER CODE END Header */

/* Define to prevent recursive inclusion -------------------------------------*/
#ifndef __MAIN_H
#define __MAIN_H

#ifdef __cplusplus
extern "C" {
#endif

/* Includes ------------------------------------------------------------------*/
#include "stm32f4xx_hal.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */

/* USER CODE END Includes */

/* Exported types ------------------------------------------------------------*/
/* USER CODE BEGIN ET */

/* USER CODE END ET */

/* Exported constants --------------------------------------------------------*/
/* USER CODE BEGIN EC */

/* USER CODE END EC */

/* Exported macro ------------------------------------------------------------*/
/* USER CODE BEGIN EM */

/* USER CODE END EM */

void HAL_TIM_MspPostInit(TIM_HandleTypeDef *htim);

/* Exported functions prototypes ---------------------------------------------*/
void Error_Handler(void);

/* USER CODE BEGIN EFP */

/* USER CODE END EFP */

/* Private defines -----------------------------------------------------------*/
#define OUT1_LED_Pin GPIO_PIN_13
#define OUT1_LED_GPIO_Port GPIOC
#define ADC_POT_Pin GPIO_PIN_1
#define ADC_POT_GPIO_Port GPIOA
#define ADC_SENSOR_Pin GPIO_PIN_4
#define ADC_SENSOR_GPIO_Port GPIOA
#define PWM1_Pin GPIO_PIN_5
#define PWM1_GPIO_Port GPIOA
#define OUT2_EXT_Pin GPIO_PIN_12
#define OUT2_EXT_GPIO_Port GPIOB
#define PWM2_Pin GPIO_PIN_8
#define PWM2_GPIO_Port GPIOA

/* USER CODE BEGIN Private defines */

/* USER CODE END Private defines */

#ifdef __cplusplus
}
#endif

#endif /* __MAIN_H */
