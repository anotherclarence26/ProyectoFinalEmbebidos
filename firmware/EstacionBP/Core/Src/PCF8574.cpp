/*
 * PCF8574.cpp  (módulo pcf8574)
 *
 *  Created on: Nov 3, 2026
 *      Author: arley  (clase vista en clase)
 *  Completada para el trabajo final (ver PCF8574.h).
 */
#include "PCF8574.h"
#include "app_config.h"

PCF8574::PCF8574(I2C_HandleTypeDef &i2c, uint8_t direccion) :
    i2c(i2c), direccion(direccion)
{
}

uint8_t PCF8574::LeerRegistro()
{
    uint8_t valor = 0xFF;
    estado = HAL_I2C_Master_Receive(&i2c, (uint16_t)(direccion << 1), &valor, 1, I2C_TIMEOUT_MS);
    return valor;
}

void PCF8574::dec2bin(uint8_t valor, uint8_t *arreglo)
{
    /* arreglo[i] = bit i (LSB en la posición 0), igual que en clase */
    for (uint8_t i = 0; i < 8; i++) {
        arreglo[i] = (valor >> i) & 1u;
    }
}

void PCF8574::LeerRegistro(uint8_t *registro)
{
    uint8_t valorCompleto = LeerRegistro();
    dec2bin(valorCompleto, registro);
}

void PCF8574::EscribirRegistro(uint8_t valor)
{
    valor |= mascaraEntradas;          /* las entradas se mantienen en 1 (pull-up débil) */
    estado = HAL_I2C_Master_Transmit(&i2c, (uint16_t)(direccion << 1), &valor, 1, I2C_TIMEOUT_MS);
    if (estado == HAL_OK) salida = valor;
}

bool PCF8574::LeerPin(uint8_t pin)
{
    uint8_t mascara = (uint8_t)(1u << (pin & 7u));
    uint8_t temp = LeerRegistro() & mascara;
    return temp != 0;
}

void PCF8574::EscribirPin(uint8_t pin, bool valor)
{
    /* Lectura-modificación-escritura sobre el registro sombra.
     * No se usa LeerRegistro() porque en un pin de entrada presionado
     * se leería 0 y se "apagaría" su pull-up por accidente. */
    uint8_t mascara = (uint8_t)(1u << (pin & 7u));
    uint8_t nuevo = valor ? (uint8_t)(salida | mascara) : (uint8_t)(salida & ~mascara);
    EscribirRegistro(nuevo);
}

bool PCF8574::VerificarDireccion()
{
    estado = HAL_I2C_IsDeviceReady(&i2c, (uint16_t)(direccion << 1), 2, I2C_TIMEOUT_MS);
    return estado == HAL_OK;
}

/* Secuencia de prueba de clase: 1 LED a la vez (LEDs activos en bajo);
 * los bits configurados como entrada no se tocan (EscribirRegistro los fuerza a 1).
 * La versión original usaba HAL_Delay(700*(i+1)) -> hasta 4,9 s bloqueado,
 * lo que el enunciado prohíbe porque impide atender el USB. Ahora se
 * reinicia la secuencia y PasoSecuencia() la avanza desde el while(1). */
static const uint8_t secuencia[] = {0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0xFF, 0x00};

void PCF8574::SecuenciaPrueba()
{
    pasoSecuencia = 1;
    tSecuencia = HAL_GetTick();
    EscribirRegistro((uint8_t)~secuencia[0]);
}

bool PCF8574::PasoSecuencia()
{
    if (pasoSecuencia == 0) return false;
    if ((uint32_t)(HAL_GetTick() - tSecuencia) < 250u) return true;
    tSecuencia = HAL_GetTick();
    if (pasoSecuencia >= sizeof(secuencia)) {
        pasoSecuencia = 0;
        EscribirRegistro(0xFF);          /* todos apagados */
        return false;
    }
    EscribirRegistro((uint8_t)~secuencia[pasoSecuencia]);
    pasoSecuencia++;
    return true;
}
