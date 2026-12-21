/* main() lives here, but the handler is defined in isr_other.c and not declared here:
 * SDCC leaves it out of the vector table. */
#include <stdint.h>
extern volatile uint8_t flag;
void main(void) { for (;;) { flag = 0; } }
