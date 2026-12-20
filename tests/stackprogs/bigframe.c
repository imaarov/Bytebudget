/* Arguments passed on the stack, and a local array bigger than 255 bytes. */
#include <stdint.h>
volatile uint8_t sink;
uint32_t sum4(uint32_t a, uint32_t b, uint32_t c, uint32_t d) { return a + b + c + d; }
void fill(void) {
    volatile uint8_t big[300];
    uint16_t i;
    for (i = 0; i < 300; i += 50) big[i] = (uint8_t)i;
    sink = big[100];
}
void main(void) {
    volatile uint32_t v = 7;
    v = sum4(v, v + 1, v + 2, v + 3);
    fill();
    for (;;) ;
}
