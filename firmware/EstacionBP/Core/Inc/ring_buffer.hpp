/*
 * ring_buffer.hpp
 *
 * Búfer circular (FIFO) de un productor y un consumidor.
 * Pensado para que una ISR escriba (push) y el bucle principal lea (pop),
 * o al revés, sin deshabilitar interrupciones: cada índice solo lo
 * modifica un lado (head = productor, tail = consumidor).
 * SIZE debe ser potencia de 2.
 */
#ifndef RING_BUFFER_HPP
#define RING_BUFFER_HPP

#include <stdint.h>
#include <stddef.h>

template <size_t SIZE>
class RingBuffer {
    static_assert((SIZE & (SIZE - 1)) == 0, "SIZE debe ser potencia de 2");
public:
    bool push(uint8_t b) {
        uint32_t h = head;
        uint32_t next = (h + 1u) & (SIZE - 1u);
        if (next == tail) { overflow = true; return false; }   /* lleno */
        data[h] = b;
        head = next;
        return true;
    }
    bool pop(uint8_t &b) {
        uint32_t t = tail;
        if (t == head) return false;                             /* vacío */
        b = data[t];
        tail = (t + 1u) & (SIZE - 1u);
        return true;
    }
    size_t used() const { return (head - tail) & (SIZE - 1u); }
    size_t free() const { return (SIZE - 1u) - used(); }
    bool empty() const { return head == tail; }
    void clear() { tail = head; }
    bool takeOverflow() { bool o = overflow; overflow = false; return o; }

private:
    uint8_t data[SIZE];
    volatile uint32_t head = 0;
    volatile uint32_t tail = 0;
    volatile bool overflow = false;
};

#endif /* RING_BUFFER_HPP */
