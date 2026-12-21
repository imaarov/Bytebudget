#include "adc.h"
#include "stm8s103.h"

void adc_init(void)
{
    ADC_CSR = 3;       /* channel AIN3 */
    ADC_CR1 = 1;       /* switch the converter on */
}

uint16_t adc_read(void)
{
    ADC_CR1 = 1;       /* start one conversion */
    while (!(ADC_CSR & 0x80)) ;
    ADC_CSR &= (uint8_t)~0x80;
    {
        uint8_t low = ADC_DRL;   /* right aligned: read DRL first */
        return (uint16_t)(((uint16_t)ADC_DRH << 8) | low);
    }
}

/* 10 bit counts of a 3.3 V reference. */
uint16_t adc_to_millivolts(uint16_t counts)
{
    return (uint16_t)(((uint32_t)counts * 3300UL) / 1023UL);
}
