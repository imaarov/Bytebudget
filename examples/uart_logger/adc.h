#ifndef ADC_H
#define ADC_H
#include <stdint.h>
void adc_init(void);
uint16_t adc_read(void);
uint16_t adc_to_millivolts(uint16_t counts);
#endif
