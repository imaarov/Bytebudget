#include "clock.h"
#include "stm8s103.h"

static volatile uint32_t ticks;

/* 16 MHz from the internal oscillator, no divider. */
void clock_init(void) { CLK_CKDIVR = 0; }

/* TIM4: 16 MHz / 128 / 125 = 1 kHz, one interrupt per millisecond. */
void tick_init(void)
{
    TIM4_PSCR = 7;
    TIM4_ARR = 124;
    TIM4_SR = 0;
    TIM4_IER = 1;
    TIM4_CR1 = 1;
}

void tim4_update_isr(void) __interrupt(23)
{
    TIM4_SR = 0;
    ticks++;
}

uint32_t millis(void)
{
    uint32_t copy;
    disable_interrupts();
    copy = ticks;
    enable_interrupts();
    return copy;
}
