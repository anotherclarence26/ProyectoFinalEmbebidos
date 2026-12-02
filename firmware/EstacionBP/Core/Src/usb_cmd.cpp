/*
 * usb_cmd.cpp  (módulo usb_cmd – intérprete del protocolo)
 */
#include "usb_cmd.hpp"
#include "app.h"
#include "app_config.h"
#include "transport.hpp"
#include "adc_acq.hpp"
#include "spectrum.hpp"
#include "fmt.hpp"
#include "main.h"
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include <stdio.h>

extern I2C_HandleTypeDef hi2c1;

CommandProcessor cmd;

/* ======================= utilidades de análisis ======================= */

static bool eq(const char *a, const char *b) { return strcmp(a, b) == 0; }

/* Entero decimal o hexadecimal (0x..). Rechaza basura al final. */
static bool parseU32(const char *s, uint32_t &v)
{
    if (s == nullptr || *s == '\0' || *s == '-') return false;
    char *end;
    unsigned long r = strtoul(s, &end, 0);
    if (*end != '\0') return false;
    v = (uint32_t)r;
    return true;
}

static bool parseF(const char *s, float &v)
{
    if (s == nullptr || *s == '\0') return false;
    char *end;
    v = strtof(s, &end);
    return *end == '\0';
}

static bool esPotenciaDe2(uint32_t n) { return n && ((n & (n - 1)) == 0); }

/* ============================== núcleo ============================== */

void CommandProcessor::err(const char *motivo)
{
    transport.printf("ERR %s\n", motivo);
}

void CommandProcessor::handle(char *line)
{
    /* a mayúsculas y separación en tokens por espacios/tabs */
    for (char *p = line; *p; p++) *p = (char)toupper((unsigned char)*p);
    ntok = 0;
    char *save = nullptr;
    for (char *t = strtok_r(line, " \t", &save); t && ntok < MAX_TOK; t = strtok_r(nullptr, " \t", &save)) {
        tok[ntok++] = t;
    }
    for (int i = ntok; i < MAX_TOK; i++) tok[i] = nullptr;
    if (ntok == 0) return;

    const char *c = tok[0];
    if      (eq(c, "PING"))   cmdPing();
    else if (eq(c, "ID"))     cmdId();
    else if (eq(c, "HELP"))   cmdHelp();
    else if (eq(c, "STATUS")) cmdStatus();
    else if (eq(c, "I2C"))    cmdI2c();
    else if (eq(c, "PCF"))    cmdPcf();
    else if (eq(c, "OUT"))    cmdOut();
    else if (eq(c, "PWM"))    cmdPwm();
    else if (eq(c, "ADC"))    cmdAdc();
    else if (eq(c, "FFT"))    cmdFft();
    else                      err("CMD_DESCONOCIDO");
}

void CommandProcessor::cmdPing()
{
    transport.print("OK PONG\n");
}

void CommandProcessor::cmdId()
{
#if APP_TRANSPORT == APP_TRANSPORT_USB
    const char *tr = "USB";
#else
    const char *tr = "UART";
#endif
    transport.printf("OK %s %s STM32F4 %s\n", APP_NOMBRE, APP_VERSION, tr);
}

void CommandProcessor::cmdHelp()
{
    transport.print("OK PING|ID|STATUS|I2C SCAN|PCF WR a v|PCF RD a|PCF PIN a p v|PCF CFG a m|PCF TEST a"
                    "|OUT n ON/OFF/TOGGLE/?|PWM n [FREQ f] [DUTY d] [ON/OFF]|PWM n ?"
                    "|ADC RD c|ADC FS f|ADC STREAM c ms|ADC STOP|ADC BLOCK c N fs|FFT c N fs\n");
}

void CommandProcessor::cmdStatus()
{
    transport.printf("OK FS %s STREAM %s %u %lu OUT %s %s PWM1 %s %s %s PWM2 %s %s %s\n",
                     Fx(adcAcq.fs(), 3).s, streamOn ? "ON" : "OFF", streamCh, (unsigned long)streamMs,
                     salidas[0].isOn() ? "ON" : "OFF", salidas[1].isOn() ? "ON" : "OFF",
                     Fx(pwm[0].frequency(), 3).s, Fx(pwm[0].duty(), 2).s, pwm[0].enabled() ? "ON" : "OFF",
                     Fx(pwm[1].frequency(), 3).s, Fx(pwm[1].duty(), 2).s, pwm[1].enabled() ? "ON" : "OFF");
}

/* ------------------------------- I2C ------------------------------- */

void CommandProcessor::cmdI2c()
{
    if (ntok != 2 || !eq(tok[1], "SCAN")) { err("ARGS"); return; }
    char buf[8 * 5 * 4 + 16];
    int n = snprintf(buf, sizeof(buf), "OK");
    int encontrados = 0;
    for (uint8_t a = 0x08; a <= 0x77; a++) {
        HAL_StatusTypeDef st = HAL_I2C_IsDeviceReady(&hi2c1, (uint16_t)(a << 1), 1, 2);
        if (st == HAL_OK) {
            if (n < (int)sizeof(buf) - 6) n += snprintf(buf + n, sizeof(buf) - n, " 0x%02X", a);
            encontrados++;
        } else if (st == HAL_BUSY) {
            /* Bus ocupado: SDA/SCL en bajo (sin pull-ups, sin dispositivos o
             * cortocircuito). Se aborta de inmediato en lugar de esperar
             * ~25 ms por cada una de las 112 direcciones, y se reinicia el I2C. */
            HAL_I2C_DeInit(&hi2c1);
            HAL_I2C_Init(&hi2c1);
            err("I2C_BUS");
            return;
        }
    }
    if (encontrados == 0) n += snprintf(buf + n, sizeof(buf) - n, " NONE");
    snprintf(buf + n, sizeof(buf) - n, "\n");
    transport.print(buf);
}

/* ------------------------------- PCF ------------------------------- */

/* ERR I2C_BUS si el bus está bloqueado (se reinicia el periférico);
 * ERR I2C_NACK 0xNN si el bus está bien pero nadie responde en esa dirección. */
void CommandProcessor::pcfError(PCF8574 *p, uint32_t dir)
{
    if (p == nullptr) return;
    if (p->estadoHal() == HAL_BUSY || p->estadoHal() == HAL_TIMEOUT) {
        HAL_I2C_DeInit(&hi2c1);
        HAL_I2C_Init(&hi2c1);
        err("I2C_BUS");
    } else {
        transport.printf("ERR I2C_NACK 0x%02lX\n", (unsigned long)dir);
    }
}

void CommandProcessor::cmdPcf()
{
    if (ntok < 3) { err("ARGS"); return; }
    uint32_t dir;
    if (!parseU32(tok[2], dir) || dir > 0x7F) { err("DIRECCION"); return; }
    PCF8574 *p = App_Pcf((uint8_t)dir);
    if (p == nullptr) { err("DIRECCION"); return; }
    const char *sub = tok[1];

    if (eq(sub, "WR") && ntok == 4) {
        uint32_t v;
        if (!parseU32(tok[3], v) || v > 0xFF) { err("VALOR"); return; }
        p->EscribirRegistro((uint8_t)v);
        if (!p->ok()) { pcfError(p, dir); return; }
        transport.print("OK\n");
    } else if (eq(sub, "RD") && ntok == 3) {
        uint8_t v = p->LeerRegistro();
        if (!p->ok()) { pcfError(p, dir); return; }
        transport.printf("OK 0x%02X\n", v);
    } else if (eq(sub, "PIN") && ntok == 5) {
        uint32_t pin, v;
        if (!parseU32(tok[3], pin) || pin > 7 || !parseU32(tok[4], v) || v > 1) { err("ARGS"); return; }
        p->EscribirPin((uint8_t)pin, v != 0);
        if (!p->ok()) { pcfError(p, dir); return; }
        transport.printf("OK 0x%02X\n", p->getSalida());
    } else if (eq(sub, "GET") && ntok == 4) {
        uint32_t pin;
        if (!parseU32(tok[3], pin) || pin > 7) { err("ARGS"); return; }
        bool b = p->LeerPin((uint8_t)pin);
        if (!p->ok()) { pcfError(p, dir); return; }
        transport.printf("OK %d\n", b ? 1 : 0);
    } else if (eq(sub, "CFG") && (ntok == 3 || ntok == 4)) {
        /* PCF CFG a [mascara]: bits en 1 = entradas (se mantienen en 1 al escribir) */
        if (ntok == 4) {
            uint32_t m;
            if (!parseU32(tok[3], m) || m > 0xFF) { err("VALOR"); return; }
            p->setMascaraEntradas((uint8_t)m);
            p->EscribirRegistro(p->getSalida());       /* aplica la nueva máscara */
            if (!p->ok()) { pcfError(p, dir); return; }
        }
        transport.printf("OK 0x%02X\n", p->getMascaraEntradas());
    } else if (eq(sub, "TEST") && ntok == 3) {
        if (!p->VerificarDireccion()) { pcfError(p, dir); return; }
        p->SecuenciaPrueba();
        transport.print("OK\n");
    } else {
        err("ARGS");
    }
}

/* ------------------------- Salidas digitales ------------------------- */

void CommandProcessor::reportOut(int n)
{
    transport.printf("OK %d %s\n", n, salidas[n - 1].isOn() ? "ON" : "OFF");
}

void CommandProcessor::cmdOut()
{
    if (ntok == 2 && eq(tok[1], "STATUS")) {
        transport.printf("OK 1 %s 2 %s\n", salidas[0].isOn() ? "ON" : "OFF", salidas[1].isOn() ? "ON" : "OFF");
        return;
    }
    uint32_t n;
    if (ntok != 3 || !parseU32(tok[1], n) || n < 1 || n > OUT_NUM) { err("ARGS"); return; }
    DigitalOutput &o = salidas[n - 1];
    const char *a = tok[2];
    if      (eq(a, "ON"))     o.on();
    else if (eq(a, "OFF"))    o.off();
    else if (eq(a, "TOGGLE")) o.toggle();
    else if (eq(a, "?"))      { /* solo consulta */ }
    else { err("ARGS"); return; }
    reportOut((int)n);
}

/* -------------------------------- PWM -------------------------------- */

void CommandProcessor::reportPwm(int n)
{
    PwmChannel &p = pwm[n - 1];
    transport.printf("OK %d FREQ %s DUTY %s %s\n", n, Fx(p.frequency(), 3).s, Fx(p.duty(), 2).s,
                     p.enabled() ? "ON" : "OFF");
}

/* PWM n [FREQ f] [DUTY d] [ON|OFF] | PWM n ? */
void CommandProcessor::cmdPwm()
{
    uint32_t n;
    if (ntok < 3 || !parseU32(tok[1], n) || n < 1 || n > PWM_NUM_CANALES) { err("ARGS"); return; }
    PwmChannel &p = pwm[n - 1];
    if (ntok == 3 && eq(tok[2], "?")) { reportPwm((int)n); return; }

    /* Primero se valida todo y luego se aplica (no quedan cambios a medias) */
    bool hayF = false, hayD = false, hayEn = false, en = true;
    float f = 0, d = 0;
    for (int i = 2; i < ntok; i++) {
        if (eq(tok[i], "FREQ") && i + 1 < ntok) {
            if (!parseF(tok[++i], f) || f < PWM_FREQ_MIN_HZ || f > PWM_FREQ_MAX_HZ) { err("RANGO_FREQ"); return; }
            hayF = true;
        } else if (eq(tok[i], "DUTY") && i + 1 < ntok) {
            if (!parseF(tok[++i], d) || d < 0.0f || d > 100.0f) { err("RANGO_DUTY"); return; }
            hayD = true;
        } else if (eq(tok[i], "ON"))  { hayEn = true; en = true; }
        else if (eq(tok[i], "OFF"))   { hayEn = true; en = false; }
        else { err("ARGS"); return; }
    }
    if (hayF) p.setFrequency(f);
    if (hayD) p.setDuty(d);
    if (hayEn) p.enable(en);
    reportPwm((int)n);
}

/* -------------------------------- ADC -------------------------------- */

void CommandProcessor::cmdAdc()
{
    if (ntok < 2) { err("ARGS"); return; }
    const char *sub = tok[1];
    uint32_t ch;

    if (eq(sub, "RD") && ntok == 3) {
        if (eq(tok[2], "ALL")) {
            uint16_t a = adcAcq.latest(0), b = adcAcq.latest(1);
            transport.printf("OK %u %s %u %s\n", a, Fx(AdcAcquisition::toVolts(a), 3).s,
                             b, Fx(AdcAcquisition::toVolts(b), 3).s);
            return;
        }
        if (!parseU32(tok[2], ch) || ch >= ADC_NUM_CANALES) { err("CANAL"); return; }
        uint16_t v = adcAcq.latest((uint8_t)ch);
        transport.printf("OK %u %s\n", v, Fx(AdcAcquisition::toVolts(v), 3).s);

    } else if (eq(sub, "FS") && ntok == 3) {
        float f;
        if (!parseF(tok[2], f) || !adcAcq.setFs(f)) { err("RANGO_FS"); return; }
        transport.printf("OK %s\n", Fx(adcAcq.fs(), 3).s);

    } else if (eq(sub, "STREAM") && ntok == 4) {
        uint32_t ms;
        if (eq(tok[2], "ALL")) ch = 2;
        else if (!parseU32(tok[2], ch) || ch >= ADC_NUM_CANALES) { err("CANAL"); return; }
        if (!parseU32(tok[3], ms) || ms < ADC_STREAM_MIN_MS || ms > ADC_STREAM_MAX_MS) { err("RANGO_MS"); return; }
        streamCh = (uint8_t)ch;
        streamMs = ms;
        streamT0 = HAL_GetTick();
        streamPerdidas = 0;
        uint16_t dummy;                 /* reinicia los promedios */
        adcAcq.takeAverage(0, dummy);
        adcAcq.takeAverage(1, dummy);
        streamOn = true;
        transport.print("OK\n");

    } else if (eq(sub, "STOP") && ntok == 2) {
        streamOn = false;
        transport.print("OK\n");

    } else if (eq(sub, "BLOCK") && ntok == 5) {
        uint32_t n;
        float fs;
        if (pendiente != Pend::Nada) { err("OCUPADO"); return; }
        if (!parseU32(tok[2], ch) || ch >= ADC_NUM_CANALES) { err("CANAL"); return; }
        if (!parseU32(tok[3], n) || !esPotenciaDe2(n) || n < ADC_BLOCK_MIN || n > ADC_BLOCK_MAX) { err("N_POT2"); return; }
        if (!parseF(tok[4], fs) || !adcAcq.setFs(fs)) { err("RANGO_FS"); return; }
        adcAcq.startBlock((uint8_t)ch, (uint16_t)n);
        fsBloque = adcAcq.fs();
        pendiente = Pend::Data;
        bloqueDeadline = HAL_GetTick() + (uint32_t)(1000.0f * (float)(n + ADC_DMA_PARES + 2u) / fsBloque) + 1000u;
        /* "OK BLOCK" confirma ya el comando; la línea DATA llega al terminar la captura */
        transport.print("OK BLOCK\n");

    } else {
        err("ARGS");
    }
}

/* FFT c N fs : captura y calcula la FFT en el STM32 (CMSIS-DSP) */
void CommandProcessor::cmdFft()
{
#if APP_USE_CMSIS_DSP
    uint32_t ch, n;
    float fs;
    if (ntok != 4) { err("ARGS"); return; }
    if (pendiente != Pend::Nada) { err("OCUPADO"); return; }
    if (!parseU32(tok[1], ch) || ch >= ADC_NUM_CANALES) { err("CANAL"); return; }
    if (!parseU32(tok[2], n) || !esPotenciaDe2(n) || n < ADC_BLOCK_MIN || n > ADC_BLOCK_MAX) { err("N_POT2"); return; }
    if (!parseF(tok[3], fs) || !adcAcq.setFs(fs)) { err("RANGO_FS"); return; }
    adcAcq.startBlock((uint8_t)ch, (uint16_t)n);
    fsBloque = adcAcq.fs();
    pendiente = Pend::Fft;
    bloqueDeadline = HAL_GetTick() + (uint32_t)(1000.0f * (float)(n + ADC_DMA_PARES + 2u) / fsBloque) + 1000u;
    transport.print("OK FFT\n");
#else
    err("NO_SOPORTADO");
#endif
}

/* ============================ tareas periódicas ============================ */

void CommandProcessor::poll()
{
    const uint32_t ahora = HAL_GetTick();

    /* ---- envío continuo del ADC ---- */
    if (streamOn && (uint32_t)(ahora - streamT0) >= streamMs) {
        streamT0 += streamMs;
        if ((uint32_t)(ahora - streamT0) > 10u * streamMs) streamT0 = ahora;  /* evita ráfagas */
        if (!enviandoData && transport.txFree() > 128) {
            for (uint8_t c = 0; c < ADC_NUM_CANALES; c++) {
                if (streamCh != 2 && streamCh != c) continue;
                uint16_t v;
                adcAcq.takeAverage(c, v);
                transport.printf("ADC %u %u %s %lu\n", c, v, Fx(AdcAcquisition::toVolts(v), 3).s,
                                 (unsigned long)ahora);
            }
        } else {
            streamPerdidas++;
        }
    }

    /* ---- captura de bloque / FFT ---- */
    if (pendiente == Pend::Nada) return;

    if (!enviandoData) {
        AdcAcquisition::Bloque st = adcAcq.blockState();
        if (st == AdcAcquisition::Bloque::Capturando) {
            if ((int32_t)(ahora - bloqueDeadline) > 0) {
                adcAcq.releaseBlock();
                pendiente = Pend::Nada;
                transport.print("EVT TIMEOUT_ADC\n");   /* asíncrono */
            }
            return;
        }
        if (st != AdcAcquisition::Bloque::Listo) return;

        if (pendiente == Pend::Fft) {
            SpectrumResult r;
            if (Spectrum_Compute(adcAcq.blockData(), adcAcq.blockSize(), fsBloque, r)) {
                transport.printf("FFT %u %u %s %s %s %s %s %lu\n",
                                 adcAcq.blockChannel(), adcAcq.blockSize(), Fx(fsBloque, 3).s,
                                 Fx(r.df, 4).s, Fx(r.fPico, 3).s, Fx(r.amplitud, 4).s, Fx(r.fMax, 3).s,
                                 (unsigned long)r.ciclos);
            } else {
                transport.print("EVT ERROR_FFT\n");
            }
            adcAcq.releaseBlock();
            pendiente = Pend::Nada;
            return;
        }
        /* Pend::Data: encabezado y luego los valores en varias vueltas */
        if (transport.txFree() < 64) return;
        transport.printf("DATA %u %s %u", adcAcq.blockSize(), Fx(fsBloque, 3).s, adcAcq.blockChannel());
        enviandoData = true;
        idxEnvio = 0;
    }

    /* Envío incremental: solo lo que cabe en la cola TX en esta vuelta */
    const uint16_t *d = adcAcq.blockData();
    const uint16_t n = adcAcq.blockSize();
    char num[8];
    while (idxEnvio < n && transport.txFree() > 16) {
        int k = snprintf(num, sizeof(num), " %u", d[idxEnvio]);
        transport.write(num, (size_t)k);
        idxEnvio++;
    }
    if (idxEnvio >= n && transport.txFree() > 2) {
        transport.write("\n", 1);
        enviandoData = false;
        adcAcq.releaseBlock();
        pendiente = Pend::Nada;
    }
}
