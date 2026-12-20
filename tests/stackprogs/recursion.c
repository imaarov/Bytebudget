/* Recursion depth is only known at run time, so the tool can only give a lower bound. */
#include <stdint.h>
volatile uint8_t limit = 6, sink;
uint8_t rec(uint8_t n) {
    volatile uint8_t pad[4];
    pad[0] = n;
    if (n == 0) return 0;
    return rec(n - 1) + pad[0];
}
void main(void) { sink = rec(limit); for (;;) ; }
