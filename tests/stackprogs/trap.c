/* The trap instruction pushes the same 9 bytes as an interrupt, then runs the TRAP handler. */
#include <stdint.h>
volatile uint8_t sink;
uint8_t helper(uint8_t x) { volatile uint8_t t[3]; t[0] = x; t[2] = x + 1; return t[0] + t[2]; }
void trap_handler(void) __trap { volatile uint8_t t[6]; t[0] = 1; sink = helper(t[0]); }
void fire(void) { volatile uint8_t t[4]; t[0] = 0; __asm trap __endasm; sink = t[0]; }
void main(void) { fire(); for (;;) ; }
