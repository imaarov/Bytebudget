#include <stdint.h>
volatile uint8_t flag;
void timer_isr(void) __interrupt(23) { flag = 1; }
