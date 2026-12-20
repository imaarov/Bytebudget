/* A dense switch becomes a jump table; every case is run, the deepest one counts. */
#include <stdint.h>
volatile uint8_t sink;
void a(void) { volatile uint8_t t[2]; t[0] = 1; sink = t[0]; }
void b(void) { volatile uint8_t t[12]; t[0] = 2; sink = t[0]; }
void c(void) { volatile uint8_t t[6]; t[0] = 3; sink = t[0]; }
void dispatch(uint8_t k) {
    switch (k) {
    case 0: a(); break;
    case 1: b(); break;
    case 2: c(); break;
    case 3: sink = 9; break;
    case 4: a(); c(); break;
    case 5: sink = 5; break;
    case 6: c(); break;
    default: break;
    }
}
void main(void) {
    uint8_t i;
    for (i = 0; i < 8; i++) dispatch(i);
    for (;;) ;
}
