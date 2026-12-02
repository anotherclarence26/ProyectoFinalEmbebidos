/*
 * PCF8574.h  (módulo pcf8574)
 *
 *  Created on: Nov 3, 2026
 *      Author: arley  (clase vista en clase)
 *  Completada para el trabajo final: EscribirPin con registro sombra,
 *  reporte de errores I2C (NACK/timeout) y secuencia de prueba no bloqueante.
 *
 *  El PCF8574 es cuasi-bidireccional: para usar un pin como ENTRADA
 *  primero se escribe '1' en él (pull-up débil interno) y luego se lee.
 *  Para LEDs se recomienda conexión "sink": VCC -> R -> LED -> Pn
 *  (LED encendido con Pn = 0), por eso SecuenciaPrueba escribe ~valor.
 *
 *  Máscara de entradas: los bits en 1 de 'mascaraEntradas' son entradas y
 *  SIEMPRE se escriben en 1 (así nunca se anula su pull-up interno). Con un
 *  solo expansor: P0–P3 = LEDs y P4–P7 = pulsadores -> máscara 0xF0.
 */
#ifndef PCF8574_H_
#define PCF8574_H_

#include "main.h"
#include <stdint.h>

class PCF8574 {
public:
    PCF8574(I2C_HandleTypeDef &i2c, uint8_t direccion);

    uint8_t LeerRegistro();                    /* lectura de los 8 pines            */
    void    LeerRegistro(uint8_t *registro);   /* lectura en arreglo de 8 bits      */
    void    EscribirRegistro(uint8_t valor);   /* escritura de los 8 pines          */
    bool    LeerPin(uint8_t pin);
    void    EscribirPin(uint8_t pin, bool valor);
    bool    VerificarDireccion();              /* HAL_I2C_IsDeviceReady             */
    void    SecuenciaPrueba();                 /* versión no bloqueante: ver PasoSecuencia */
    bool    PasoSecuencia();                   /* avanza 1 paso; true mientras falten pasos */

    /* Agregados para el protocolo */
    bool     ok() const { return estado == HAL_OK; }   /* resultado de la última operación */
    HAL_StatusTypeDef estadoHal() const { return estado; }
    uint8_t  getDireccion() const { return direccion; }
    uint8_t  getSalida() const { return salida; }       /* último valor escrito          */
    void     setMascaraEntradas(uint8_t m) { mascaraEntradas = m; }
    uint8_t  getMascaraEntradas() const { return mascaraEntradas; }

    static void dec2bin(uint8_t valor, uint8_t *arreglo);

private:
    I2C_HandleTypeDef &i2c;
    uint8_t direccion;          /* dirección de 7 bits (0x20..0x27 / 0x38..0x3F) */
    uint8_t salida = 0xFF;      /* registro sombra: al encender el PCF8574 está en 0xFF */
    uint8_t mascaraEntradas = 0x00;   /* bits que son entradas (se escriben siempre en 1) */
    HAL_StatusTypeDef estado = HAL_OK;
    uint8_t pasoSecuencia = 0;
    uint32_t tSecuencia = 0;
};

#endif /* PCF8574_H_ */
