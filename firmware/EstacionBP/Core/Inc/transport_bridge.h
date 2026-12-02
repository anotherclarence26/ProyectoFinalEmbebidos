/*
 * transport_bridge.h
 * Funciones C que el código generado por CubeMX (usbd_cdc_if.c, en C)
 * llama para entregar bytes al módulo de transporte (C++).
 */
#ifndef TRANSPORT_BRIDGE_H
#define TRANSPORT_BRIDGE_H

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

void Transport_OnRxBytes(const uint8_t *buf, uint32_t len);
void Transport_OnTxComplete(void);

#ifdef __cplusplus
}
#endif

#endif /* TRANSPORT_BRIDGE_H */
