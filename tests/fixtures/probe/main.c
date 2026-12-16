#include <stdint.h>
uint32_t scale(uint32_t x);
volatile uint32_t out;
void tim_isr(void) __interrupt(23) { out++; }
void main(void) { for (;;) out = scale(out); }
