                                      1 ;--------------------------------------------------------
                                      2 ; File Created by SDCC : free open source ANSI-C Compiler
                                      3 ; Version 4.2.0 #13081 (Linux)
                                      4 ;--------------------------------------------------------
                                      5 	.module a_very_long_module_name_for_testing
                                      6 	.optsdcc -mstm8
                                      7 	
                                      8 ;--------------------------------------------------------
                                      9 ; Public variables in this module
                                     10 ;--------------------------------------------------------
                                     11 	.globl _main
                                     12 	.globl _this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok
                                     13 	.globl _printf
                                     14 	.globl _msg
                                     15 	.globl _putchar
                                     16 ;--------------------------------------------------------
                                     17 ; ram data
                                     18 ;--------------------------------------------------------
                                     19 	.area DATA
                                     20 ;--------------------------------------------------------
                                     21 ; ram data
                                     22 ;--------------------------------------------------------
                                     23 	.area INITIALIZED
      000001                         24 _msg::
      000001                         25 	.ds 2
                                     26 ;--------------------------------------------------------
                                     27 ; Stack segment in internal ram
                                     28 ;--------------------------------------------------------
                                     29 	.area	SSEG
      000003                         30 __start__stack:
      000003                         31 	.ds	1
                                     32 
                                     33 ;--------------------------------------------------------
                                     34 ; absolute external ram data
                                     35 ;--------------------------------------------------------
                                     36 	.area DABS (ABS)
                                     37 
                                     38 ; default segment ordering for linker
                                     39 	.area HOME
                                     40 	.area GSINIT
                                     41 	.area GSFINAL
                                     42 	.area CONST
                                     43 	.area INITIALIZER
                                     44 	.area CODE
                                     45 
                                     46 ;--------------------------------------------------------
                                     47 ; interrupt vector
                                     48 ;--------------------------------------------------------
                                     49 	.area HOME
      008000                         50 __interrupt_vect:
      008000 82 00 80 07             51 	int s_GSINIT ; reset
                                     52 ;--------------------------------------------------------
                                     53 ; global & static initialisations
                                     54 ;--------------------------------------------------------
                                     55 	.area HOME
                                     56 	.area GSINIT
                                     57 	.area GSFINAL
                                     58 	.area GSINIT
      008007                         59 __sdcc_init_data:
                                     60 ; stm8_genXINIT() start
      008007 AE 00 00         [ 2]   61 	ldw x, #l_DATA
      00800A 27 07            [ 1]   62 	jreq	00002$
      00800C                         63 00001$:
      00800C 72 4F 00 00      [ 1]   64 	clr (s_DATA - 1, x)
      008010 5A               [ 2]   65 	decw x
      008011 26 F9            [ 1]   66 	jrne	00001$
      008013                         67 00002$:
      008013 AE 00 02         [ 2]   68 	ldw	x, #l_INITIALIZER
      008016 27 09            [ 1]   69 	jreq	00004$
      008018                         70 00003$:
      008018 D6 80 54         [ 1]   71 	ld	a, (s_INITIALIZER - 1, x)
      00801B D7 00 00         [ 1]   72 	ld	(s_INITIALIZED - 1, x), a
      00801E 5A               [ 2]   73 	decw	x
      00801F 26 F7            [ 1]   74 	jrne	00003$
      008021                         75 00004$:
                                     76 ; stm8_genXINIT() end
                                     77 	.area GSFINAL
      008021 CC 80 04         [ 2]   78 	jp	__sdcc_program_startup
                                     79 ;--------------------------------------------------------
                                     80 ; Home
                                     81 ;--------------------------------------------------------
                                     82 	.area HOME
                                     83 	.area HOME
      008004                         84 __sdcc_program_startup:
      008004 CC 80 58         [ 2]   85 	jp	_main
                                     86 ;	return from main will return to caller
                                     87 ;--------------------------------------------------------
                                     88 ; code
                                     89 ;--------------------------------------------------------
                                     90 	.area CODE
                                     91 ;	a_very_long_module_name_for_testing.c: 3: void this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok(void) { }
                                     92 ;	-----------------------------------------
                                     93 ;	 function this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok
                                     94 ;	-----------------------------------------
      008057                         95 _this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok:
      008057 81               [ 4]   96 	ret
                                     97 ;	a_very_long_module_name_for_testing.c: 4: void main(void) { this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok(); printf("%s", msg); }
                                     98 ;	-----------------------------------------
                                     99 ;	 function main
                                    100 ;	-----------------------------------------
      008058                        101 _main:
      008058 CD 80 57         [ 4]  102 	call	_this_is_a_really_long_function_name_that_goes_past_the_map_column_width_limit_ok
      00805B 3B 00 02         [ 1]  103 	push	_msg+1
      00805E 3B 00 01         [ 1]  104 	push	_msg+0
      008061 4B 24            [ 1]  105 	push	#<(___str_0+0)
      008063 4B 80            [ 1]  106 	push	#((___str_0+0) >> 8)
      008065 CD 80 84         [ 4]  107 	call	_printf
      008068 5B 04            [ 2]  108 	addw	sp, #4
      00806A 81               [ 4]  109 	ret
                                    110 ;	a_very_long_module_name_for_testing.c: 5: int putchar(int c) { return c; }
                                    111 ;	-----------------------------------------
                                    112 ;	 function putchar
                                    113 ;	-----------------------------------------
      00806B                        114 _putchar:
      00806B 81               [ 4]  115 	ret
                                    116 	.area CODE
                                    117 	.area CONST
                                    118 	.area CONST
      008024                        119 ___str_0:
      008024 25 73                  120 	.ascii "%s"
      008026 00                     121 	.db 0x00
                                    122 	.area CODE
                                    123 	.area CONST
      008027                        124 ___str_1:
      008027 68 65 6C 6C 6F 20 77   125 	.ascii "hello world, this is a long string"
             6F 72 6C 64 2C 20 74
             68 69 73 20 69 73 20
             61 20 6C 6F 6E 67 20
             73 74 72 69 6E 67
      008049 00                     126 	.db 0x00
                                    127 	.area CODE
                                    128 	.area INITIALIZER
      008055                        129 __xinit__msg:
      008055 80 27                  130 	.dw ___str_1
                                    131 	.area CABS (ABS)
