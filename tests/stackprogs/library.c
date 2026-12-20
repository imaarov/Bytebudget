/* Library routines: 32-bit and 16-bit arithmetic, float, and printf, all from SDCC's runtime. */
#include <stdint.h>
#include <stdio.h>
volatile int16_t a = 1234, b = 37;
volatile int32_t c = 100000L, d = 77;
volatile float f = 2.5f;
volatile int32_t sink;
int putchar(int ch) { sink = ch; return ch; }
void main(void) {
    sink = a / b;
    sink = a % b;
    sink = c / d;
    sink = c % d;
    sink = c * d;
    sink = (int32_t)(f * 3.0f + 1.5f);
    printf("%d %ld\n", a, c);
    for (;;) ;
}
