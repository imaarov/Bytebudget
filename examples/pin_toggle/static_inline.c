/* Same program as static_inline.c, except for one word. Compare the reports. */
#include <stdint.h>

/* Field order matches the port registers in the reference manual. */
typedef struct { volatile uint8_t ODR, IDR, DDR, CR1, CR2; } gpio_t;
#define GPIOB ((gpio_t *)0x5005)

static inline void pin_set_output(gpio_t *port, uint8_t mask) { port->DDR |= mask; port->CR1 |= mask; }
static inline void pin_toggle(gpio_t *port, uint8_t mask)     { port->ODR ^= mask; }

void main(void)
{
    pin_set_output(GPIOB, 1 << 5);
    for (;;)
        pin_toggle(GPIOB, 1 << 5);
}
