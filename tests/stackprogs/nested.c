/* Plain call chain with locals: top -> mid -> leaf, and top -> leaf. */
#include <stdint.h>
volatile uint8_t sink;
uint8_t leaf(uint8_t a) { volatile uint8_t t[5]; t[0] = a; t[4] = a + 1; return t[4]; }
uint8_t mid(uint8_t a, uint16_t b) { volatile uint8_t l[3]; l[0] = a; return leaf(a + l[0]) + (uint8_t)b; }
uint8_t top(uint8_t a) { return mid(a, 300) + leaf(a); }
void main(void) { sink = top(3); for (;;) ; }
