/* The few STM8S103F3 registers this example touches. Addresses from the
 * STM8S103F3 datasheet register map (DS5792); check them before reusing. */
#ifndef STM8S103_H
#define STM8S103_H
#include <stdint.h>

#define REG(addr) (*(volatile uint8_t *)(addr))

#define PB_ODR   REG(0x5005)
#define PB_DDR   REG(0x5007)
#define PB_CR1   REG(0x5008)

#define CLK_CKDIVR  REG(0x50C6)

#define UART1_SR    REG(0x5230)
#define UART1_DR    REG(0x5231)
#define UART1_BRR1  REG(0x5232)
#define UART1_BRR2  REG(0x5233)
#define UART1_CR2   REG(0x5235)

#define TIM4_CR1    REG(0x5340)
#define TIM4_IER    REG(0x5343)
#define TIM4_SR     REG(0x5344)
#define TIM4_PSCR   REG(0x5347)
#define TIM4_ARR    REG(0x5348)

#define ADC_CSR     REG(0x5400)
#define ADC_CR1     REG(0x5401)
#define ADC_DRH     REG(0x5404)
#define ADC_DRL     REG(0x5405)

#define enable_interrupts()  __asm__("rim")
#define disable_interrupts() __asm__("sim")
#endif
