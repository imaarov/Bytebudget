#include <stdio.h>
#include "adc.h"
#include "clock.h"
#include "stm8s103.h"
#include "uart.h"

/* SDCC builds the interrupt vector table in the file that contains main().
 * A handler defined in another file must be declared here, or it never runs. */
void tim4_update_isr(void) __interrupt(23);
void uart1_rx_isr(void) __interrupt(18);

int putchar(int c) { uart_put((char)c); return c; }

static uint8_t led_on;
static uint16_t samples[8];
static uint8_t sample_count;
static uint32_t last_blink;

static void led_set(uint8_t on)
{
    led_on = on;
    if (on) PB_ODR |= 0x20; else PB_ODR &= (uint8_t)~0x20;
}

static void led_toggle(void) { led_set(!led_on); }

static uint16_t average(void)
{
    uint32_t sum = 0;
    uint8_t i;
    for (i = 0; i < sample_count; i++) sum += samples[i];
    return sample_count ? (uint16_t)(sum / sample_count) : 0;
}

static void take_sample(void)
{
    if (sample_count < 8) samples[sample_count++] = adc_read();
    else {
        uint8_t i;
        for (i = 1; i < 8; i++) samples[i - 1] = samples[i];
        samples[7] = adc_read();
    }
}

static void print_status(void)
{
    uint16_t mv = adc_to_millivolts(average());
    printf("uptime %lu ms, avg %u mV, led %s\r\n", millis(), mv, led_on ? "on" : "off");
}

static void handle(uint8_t command)
{
    switch (command) {
    case 's': print_status(); break;
    case 'l': led_toggle(); break;
    case 'x': uart_put_hex8(sample_count); uart_puts("\r\n"); break;
    case '?': uart_puts("s status, l led, x count\r\n"); break;
    default:  uart_puts("unknown command\r\n"); break;
    }
}

void main(void)
{
    clock_init();
    PB_DDR |= 0x20;
    PB_CR1 |= 0x20;
    uart_init(9600);
    adc_init();
    tick_init();
    enable_interrupts();
    uart_puts("ready\r\n");
    for (;;) {
        int16_t c = uart_get();
        if (c >= 0) handle((uint8_t)c);
        if (millis() - last_blink >= 500) {
            last_blink = millis();
            take_sample();
        }
    }
}
