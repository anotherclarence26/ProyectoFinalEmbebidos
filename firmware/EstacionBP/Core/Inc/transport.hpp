/*
 * transport.hpp  (módulo usb_cmd – capa de transporte)
 *
 * Canal de comandos con el PC. Recepción NO bloqueante:
 *   - USB CDC: CDC_Receive_FS() (ISR de USB) llama a Transport_OnRxBytes().
 *   - UART   : HAL_UART_RxCpltCallback() guarda cada byte y rearma Receive_IT.
 * Los bytes van a un búfer circular; el bucle principal arma líneas
 * terminadas en '\n'. La transmisión también usa una cola: write()
 * solo copia al búfer y poll() la envía cuando el periférico está libre.
 */
#ifndef TRANSPORT_HPP
#define TRANSPORT_HPP

#include <stdint.h>
#include <stddef.h>
#include "app_config.h"
#include "ring_buffer.hpp"

class Transport {
public:
    void begin();
    /* Llamar en cada vuelta del while(1): mueve la cola TX al periférico. */
    void poll();
    /* Devuelve true cuando hay una línea completa en 'line' (sin \r\n). */
    bool readLine(char *line, size_t max);

    /* Escritura en la cola de transmisión (no bloquea). */
    bool write(const char *s, size_t len);
    bool print(const char *s);
    bool printf(const char *fmt, ...) __attribute__((format(printf, 2, 3)));
    size_t txFree() const { return tx.free(); }

    bool connected() const;

    /* Llamado desde la ISR de recepción. */
    void onRxBytes(const uint8_t *buf, uint32_t len);
    void onTxComplete();

    bool lineTooLong() { bool f = longLine; longLine = false; return f; }

private:
    RingBuffer<APP_RX_RING_SIZE> rx;
    RingBuffer<APP_TX_RING_SIZE> tx;
    char lineBuf[APP_LINE_MAX];
    size_t lineLen = 0;
    bool discarding = false;
    bool longLine = false;
    uint8_t txStage[APP_TX_CHUNK];   /* debe permanecer intacto mientras se envía */
    uint16_t stageLen = 0;           /* bytes preparados aún no aceptados por el USB */
    volatile bool txBusy = false;
};

extern Transport transport;

#include "transport_bridge.h"   /* Transport_OnRxBytes / Transport_OnTxComplete */

#endif /* TRANSPORT_HPP */
