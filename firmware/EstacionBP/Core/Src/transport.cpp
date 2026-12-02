/*
 * transport.cpp  (módulo usb_cmd – capa de transporte)
 */
#include "transport.hpp"
#include "main.h"
#include <stdio.h>
#include <stdarg.h>
#include <string.h>

#if APP_TRANSPORT == APP_TRANSPORT_USB
#include "usb_device.h"
#include "usbd_cdc_if.h"
extern USBD_HandleTypeDef hUsbDeviceFS;
#else
extern UART_HandleTypeDef huart2;
static uint8_t uartRxByte;
#endif

Transport transport;

void Transport::begin()
{
    lineLen = 0;
    discarding = false;
    txBusy = false;
#if APP_TRANSPORT == APP_TRANSPORT_UART
    HAL_UART_Receive_IT(&huart2, &uartRxByte, 1);   /* recepción por interrupción */
#endif
}

bool Transport::connected() const
{
#if APP_TRANSPORT == APP_TRANSPORT_USB
    return hUsbDeviceFS.dev_state == USBD_STATE_CONFIGURED;
#else
    return true;
#endif
}

/* ---------------- Recepción ---------------- */

void Transport::onRxBytes(const uint8_t *buf, uint32_t len)
{
    for (uint32_t i = 0; i < len; i++) {
        rx.push(buf[i]);            /* si se llena, se pierde el byte (se marca overflow) */
    }
}

bool Transport::readLine(char *line, size_t max)
{
    uint8_t c;
    while (rx.pop(c)) {
        if (c == '\r') continue;
        if (c == '\n') {
            if (discarding) {               /* fin de una línea demasiado larga */
                discarding = false;
                lineLen = 0;
                longLine = true;
                return false;
            }
            if (lineLen == 0) continue;     /* línea vacía */
            size_t n = (lineLen < max - 1) ? lineLen : max - 1;
            memcpy(line, lineBuf, n);
            line[n] = '\0';
            lineLen = 0;
            return true;
        }
        if (discarding) continue;
        if (lineLen < APP_LINE_MAX - 1) {
            lineBuf[lineLen++] = (char)c;
        } else {
            discarding = true;              /* se descarta hasta el próximo '\n' */
        }
    }
    return false;
}

/* ---------------- Transmisión ---------------- */

bool Transport::write(const char *s, size_t len)
{
    if (len > tx.free()) return false;      /* no se escriben mensajes a medias */
    for (size_t i = 0; i < len; i++) tx.push((uint8_t)s[i]);
    return true;
}

bool Transport::print(const char *s)
{
    return write(s, strlen(s));
}

bool Transport::printf(const char *fmt, ...)
{
    char buf[160];
    va_list ap;
    va_start(ap, fmt);
    int n = vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    if (n < 0) return false;
    if ((size_t)n >= sizeof(buf)) n = sizeof(buf) - 1;
    return write(buf, (size_t)n);
}

void Transport::onTxComplete()
{
    txBusy = false;
}

void Transport::poll()
{
#if APP_TRANSPORT == APP_TRANSPORT_USB
    if (!connected()) { tx.clear(); txBusy = false; stageLen = 0; return; }
    USBD_CDC_HandleTypeDef *hcdc = (USBD_CDC_HandleTypeDef *)hUsbDeviceFS.pClassData;
    if (hcdc == nullptr) return;
    if (txBusy) {
        if (hcdc->TxState != 0) return;     /* el host aún no recoge el bloque anterior */
        txBusy = false;
    }
    if (stageLen == 0) {
        uint8_t b;
        while (stageLen < APP_TX_CHUNK && tx.pop(b)) txStage[stageLen++] = b;
        if (stageLen == 0) return;
    }
    /* Si el endpoint está ocupado CDC_Transmit_FS devuelve USBD_BUSY:
     * el bloque se conserva y se reintenta en la próxima vuelta (nunca se espera aquí). */
    if (CDC_Transmit_FS(txStage, stageLen) == USBD_OK) {
        stageLen = 0;   /* el contenido sigue en txStage hasta que TxState vuelva a 0 */
        txBusy = true;
    }
#else
    if (txBusy || tx.empty()) return;
    if (huart2.gState != HAL_UART_STATE_READY) return;
    uint16_t n = 0;
    uint8_t b;
    while (n < APP_TX_CHUNK && tx.pop(b)) txStage[n++] = b;
    txBusy = true;
    if (HAL_UART_Transmit_IT(&huart2, txStage, n) != HAL_OK) txBusy = false;
#endif
}

/* ---------------- Puentes C ---------------- */

extern "C" void Transport_OnRxBytes(const uint8_t *buf, uint32_t len)
{
    transport.onRxBytes(buf, len);
}

extern "C" void Transport_OnTxComplete(void)
{
    transport.onTxComplete();
}

#if APP_TRANSPORT == APP_TRANSPORT_UART
extern "C" void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        transport.onRxBytes(&uartRxByte, 1);
        HAL_UART_Receive_IT(&huart2, &uartRxByte, 1);   /* rearmar */
    }
}

extern "C" void HAL_UART_TxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) transport.onTxComplete();
}

extern "C" void HAL_UART_ErrorCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        /* ORE/FE/NE: se limpia y se rearma la recepción */
        __HAL_UART_CLEAR_OREFLAG(huart);
        HAL_UART_Receive_IT(&huart2, &uartRxByte, 1);
        transport.onTxComplete();
    }
}
#endif
