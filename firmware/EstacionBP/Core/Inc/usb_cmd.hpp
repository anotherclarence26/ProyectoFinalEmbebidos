/*
 * usb_cmd.hpp  (módulo usb_cmd – intérprete del protocolo)
 *
 * Protocolo ASCII, una orden por línea terminada en '\n'.
 * Respuestas: "OK ..." | "ERR <motivo>" | mensajes asíncronos "ADC ...",
 * "DATA ...", "FFT ...". La tabla completa está en docs/protocolo.md.
 */
#ifndef USB_CMD_HPP
#define USB_CMD_HPP

#include <stdint.h>
#include <stddef.h>

class PCF8574;

class CommandProcessor {
public:
    void handle(char *line);   /* procesa una línea (se modifica al separar tokens) */
    void poll();               /* tareas periódicas: stream, envío de bloques, FFT */
    bool sendingData() const { return enviandoData; }  /* no intercalar respuestas en DATA */

private:
    static constexpr int MAX_TOK = 10;
    char *tok[MAX_TOK];
    int ntok = 0;

    void cmdPing();
    void cmdId();
    void cmdHelp();
    void cmdStatus();
    void cmdI2c();
    void cmdPcf();
    void cmdOut();
    void cmdPwm();
    void cmdAdc();
    void cmdFft();

    void reportOut(int n);
    void reportPwm(int n);
    void err(const char *motivo);
    void pcfError(PCF8574 *p, uint32_t dir);

    /* ---- stream ---- */
    bool streamOn = false;
    uint8_t streamCh = 0;          /* 0, 1 o 2 = ambos */
    uint32_t streamMs = 100;
    uint32_t streamT0 = 0;
    uint32_t streamPerdidas = 0;

    /* ---- bloque / FFT ---- */
    enum class Pend : uint8_t { Nada, Data, Fft };
    Pend pendiente = Pend::Nada;
    uint32_t bloqueDeadline = 0;
    bool enviandoData = false;
    uint16_t idxEnvio = 0;
    float fsBloque = 0.0f;
};

extern CommandProcessor cmd;

#endif /* USB_CMD_HPP */
