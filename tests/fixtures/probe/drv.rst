                                      1 ;--------------------------------------------------------
                                      2 ; File Created by SDCC : free open source ANSI-C Compiler
                                      3 ; Version 4.2.0 #13081 (Linux)
                                      4 ;--------------------------------------------------------
                                      5 	.module drv
                                      6 	.optsdcc -mstm8
                                      7 	
                                      8 ;--------------------------------------------------------
                                      9 ; Public variables in this module
                                     10 ;--------------------------------------------------------
                                     11 	.globl _table
                                     12 	.globl _scale
                                     13 	.globl _counter
                                     14 	.globl _buf
                                     15 ;--------------------------------------------------------
                                     16 ; ram data
                                     17 ;--------------------------------------------------------
                                     18 	.area DATA
      000005                         19 _buf::
      000005                         20 	.ds 16
                                     21 ;--------------------------------------------------------
                                     22 ; ram data
                                     23 ;--------------------------------------------------------
                                     24 	.area INITIALIZED
      000015                         25 _counter::
      000015                         26 	.ds 2
                                     27 ;--------------------------------------------------------
                                     28 ; absolute external ram data
                                     29 ;--------------------------------------------------------
                                     30 	.area DABS (ABS)
                                     31 
                                     32 ; default segment ordering for linker
                                     33 	.area HOME
                                     34 	.area GSINIT
                                     35 	.area GSFINAL
                                     36 	.area CONST
                                     37 	.area INITIALIZER
                                     38 	.area CODE
                                     39 
                                     40 ;--------------------------------------------------------
                                     41 ; global & static initialisations
                                     42 ;--------------------------------------------------------
                                     43 	.area HOME
                                     44 	.area GSINIT
                                     45 	.area GSFINAL
                                     46 	.area GSINIT
                                     47 ;--------------------------------------------------------
                                     48 ; Home
                                     49 ;--------------------------------------------------------
                                     50 	.area HOME
                                     51 	.area HOME
                                     52 ;--------------------------------------------------------
                                     53 ; code
                                     54 ;--------------------------------------------------------
                                     55 	.area CODE
                                     56 ;	drv.c: 5: static uint8_t helper(uint8_t i) { return table[i & 3]; }
                                     57 ;	-----------------------------------------
                                     58 ;	 function helper
                                     59 ;	-----------------------------------------
      0080B9                         60 _helper:
      0080B9 A4 03            [ 1]   61 	and	a, #0x03
      0080BB 97               [ 1]   62 	ld	xl, a
      0080BC 4F               [ 1]   63 	clr	a
      0080BD 95               [ 1]   64 	ld	xh, a
      0080BE D6 80 88         [ 1]   65 	ld	a, (_table+0, x)
      0080C1 81               [ 4]   66 	ret
                                     67 ;	drv.c: 6: uint32_t scale(uint32_t x) { return x * counter + helper((uint8_t)x); }
                                     68 ;	-----------------------------------------
                                     69 ;	 function scale
                                     70 ;	-----------------------------------------
      0080C2                         71 _scale:
      0080C2 52 04            [ 2]   72 	sub	sp, #4
      0080C4 CE 00 15         [ 2]   73 	ldw	x, _counter+0
      0080C7 90 5F            [ 1]   74 	clrw	y
      0080C9 89               [ 2]   75 	pushw	x
      0080CA 90 89            [ 2]   76 	pushw	y
      0080CC 1E 0D            [ 2]   77 	ldw	x, (0x0d, sp)
      0080CE 89               [ 2]   78 	pushw	x
      0080CF 1E 0D            [ 2]   79 	ldw	x, (0x0d, sp)
      0080D1 89               [ 2]   80 	pushw	x
      0080D2 CD 80 F3         [ 4]   81 	call	__mullong
      0080D5 5B 08            [ 2]   82 	addw	sp, #8
      0080D7 1F 03            [ 2]   83 	ldw	(0x03, sp), x
      0080D9 17 01            [ 2]   84 	ldw	(0x01, sp), y
      0080DB 7B 0A            [ 1]   85 	ld	a, (0x0a, sp)
      0080DD CD 80 B9         [ 4]   86 	call	_helper
      0080E0 90 5F            [ 1]   87 	clrw	y
      0080E2 5F               [ 1]   88 	clrw	x
      0080E3 90 97            [ 1]   89 	ld	yl, a
      0080E5 72 F9 03         [ 2]   90 	addw	y, (0x03, sp)
      0080E8 9F               [ 1]   91 	ld	a, xl
      0080E9 19 02            [ 1]   92 	adc	a, (0x02, sp)
      0080EB 02               [ 1]   93 	rlwa	x
      0080EC 19 01            [ 1]   94 	adc	a, (0x01, sp)
      0080EE 95               [ 1]   95 	ld	xh, a
      0080EF 51               [ 1]   96 	exgw	x, y
      0080F0 5B 04            [ 2]   97 	addw	sp, #4
      0080F2 81               [ 4]   98 	ret
                                     99 	.area CODE
                                    100 	.area CONST
      008088                        101 _table:
      008088 01                     102 	.db #0x01	; 1
      008089 02                     103 	.db #0x02	; 2
      00808A 03                     104 	.db #0x03	; 3
      00808B 04                     105 	.db #0x04	; 4
                                    106 	.area INITIALIZER
      00808C                        107 __xinit__counter:
      00808C 00 07                  108 	.dw #0x0007
                                    109 	.area CABS (ABS)
