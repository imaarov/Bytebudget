	.area CODE
	adc a, #0x12
	adc a, 0x12
	adc a, 0x1234
	adc a, (x)
	adc a, (0x12, x)
	adc a, (0x1234, x)
	adc a, (y)
	adc a, (0x12, y)
	adc a, (0x1234, y)
	adc a, (0x12, sp)
	add a, #0x12
	add a, 0x12
	add a, 0x1234
	add a, (x)
	add a, (0x12, x)
	add a, (0x1234, x)
	add a, (y)
	add a, (0x12, y)
	add a, (0x1234, y)
	add a, (0x12, sp)
	and a, #0x12
	and a, 0x12
	and a, 0x1234
	and a, (x)
	and a, (0x12, x)
	and a, (0x1234, x)
	and a, (y)
	and a, (0x12, y)
	and a, (0x1234, y)
	and a, (0x12, sp)
	bcp a, #0x12
	bcp a, 0x12
	bcp a, 0x1234
	bcp a, (x)
	bcp a, (0x12, x)
	bcp a, (0x1234, x)
	bcp a, (y)
	bcp a, (0x12, y)
	bcp a, (0x1234, y)
	bcp a, (0x12, sp)
	cp a, #0x12
	cp a, 0x12
	cp a, 0x1234
	cp a, (x)
	cp a, (0x12, x)
	cp a, (0x1234, x)
	cp a, (y)
	cp a, (0x12, y)
	cp a, (0x1234, y)
	cp a, (0x12, sp)
	or a, #0x12
	or a, 0x12
	or a, 0x1234
	or a, (x)
	or a, (0x12, x)
	or a, (0x1234, x)
	or a, (y)
	or a, (0x12, y)
	or a, (0x1234, y)
	or a, (0x12, sp)
	sbc a, #0x12
	sbc a, 0x12
	sbc a, 0x1234
	sbc a, (x)
	sbc a, (0x12, x)
	sbc a, (0x1234, x)
	sbc a, (y)
	sbc a, (0x12, y)
	sbc a, (0x1234, y)
	sbc a, (0x12, sp)
	sub a, #0x12
	sub a, 0x12
	sub a, 0x1234
	sub a, (x)
	sub a, (0x12, x)
	sub a, (0x1234, x)
	sub a, (y)
	sub a, (0x12, y)
	sub a, (0x1234, y)
	sub a, (0x12, sp)
	xor a, #0x12
	xor a, 0x12
	xor a, 0x1234
	xor a, (x)
	xor a, (0x12, x)
	xor a, (0x1234, x)
	xor a, (y)
	xor a, (0x12, y)
	xor a, (0x1234, y)
	xor a, (0x12, sp)
	clr a
	clr 0x12
	clr 0x1234
	clr (x)
	clr (0x12, x)
	clr (0x1234, x)
	clr (y)
	clr (0x12, y)
	clr (0x1234, y)
	clr (0x12, sp)
	cpl a
	cpl 0x12
	cpl 0x1234
	cpl (x)
	cpl (0x12, x)
	cpl (0x1234, x)
	cpl (y)
	cpl (0x12, y)
	cpl (0x1234, y)
	cpl (0x12, sp)
	dec a
	dec 0x12
	dec 0x1234
	dec (x)
	dec (0x12, x)
	dec (0x1234, x)
	dec (y)
	dec (0x12, y)
	dec (0x1234, y)
	dec (0x12, sp)
	inc a
	inc 0x12
	inc 0x1234
	inc (x)
	inc (0x12, x)
	inc (0x1234, x)
	inc (y)
	inc (0x12, y)
	inc (0x1234, y)
	inc (0x12, sp)
	neg a
	neg 0x12
	neg 0x1234
	neg (x)
	neg (0x12, x)
	neg (0x1234, x)
	neg (y)
	neg (0x12, y)
	neg (0x1234, y)
	neg (0x12, sp)
	rlc a
	rlc 0x12
	rlc 0x1234
	rlc (x)
	rlc (0x12, x)
	rlc (0x1234, x)
	rlc (y)
	rlc (0x12, y)
	rlc (0x1234, y)
	rlc (0x12, sp)
	rrc a
	rrc 0x12
	rrc 0x1234
	rrc (x)
	rrc (0x12, x)
	rrc (0x1234, x)
	rrc (y)
	rrc (0x12, y)
	rrc (0x1234, y)
	rrc (0x12, sp)
	sll a
	sll 0x12
	sll 0x1234
	sll (x)
	sll (0x12, x)
	sll (0x1234, x)
	sll (y)
	sll (0x12, y)
	sll (0x1234, y)
	sll (0x12, sp)
	sra a
	sra 0x12
	sra 0x1234
	sra (x)
	sra (0x12, x)
	sra (0x1234, x)
	sra (y)
	sra (0x12, y)
	sra (0x1234, y)
	sra (0x12, sp)
	srl a
	srl 0x12
	srl 0x1234
	srl (x)
	srl (0x12, x)
	srl (0x1234, x)
	srl (y)
	srl (0x12, y)
	srl (0x1234, y)
	srl (0x12, sp)
	swap a
	swap 0x12
	swap 0x1234
	swap (x)
	swap (0x12, x)
	swap (0x1234, x)
	swap (y)
	swap (0x12, y)
	swap (0x1234, y)
	swap (0x12, sp)
	tnz a
	tnz 0x12
	tnz 0x1234
	tnz (x)
	tnz (0x12, x)
	tnz (0x1234, x)
	tnz (y)
	tnz (0x12, y)
	tnz (0x1234, y)
	tnz (0x12, sp)
	clrw x
	clrw y
	cplw x
	cplw y
	decw x
	decw y
	incw x
	incw y
	negw x
	negw y
	rlcw x
	rlcw y
	rrcw x
	rrcw y
	sllw x
	sllw y
	sraw x
	sraw y
	srlw x
	srlw y
	swapw x
	swapw y
	tnzw x
	tnzw y
	ld a, #0x12
	ld a, 0x12
	ld 0x12, a
	ld a, 0x1234
	ld 0x1234, a
	ld a, (x)
	ld (x), a
	ld a, (0x12, x)
	ld (0x12, x), a
	ld a, (0x1234, x)
	ld (0x1234, x), a
	ld a, (y)
	ld (y), a
	ld a, (0x12, y)
	ld (0x12, y), a
	ld a, (0x1234, y)
	ld (0x1234, y), a
	ld a, (0x12, sp)
	ld (0x12, sp), a
	ld a, xl
	ld xl, a
	ld a, xh
	ld xh, a
	ld a, yl
	ld yl, a
	ld a, yh
	ld yh, a
	ldw x, #0x1234
	ldw x, 0x12
	ldw x, 0x1234
	ldw x, (x)
	ldw x, (0x12, x)
	ldw x, (0x1234, x)
	ldw x, (0x12, sp)
	ldw x, y
	ldw x, sp
	ldw y, #0x1234
	ldw y, 0x12
	ldw y, 0x1234
	ldw y, (y)
	ldw y, (0x12, y)
	ldw y, (0x1234, y)
	ldw y, (0x12, sp)
	ldw y, x
	ldw y, sp
	ldw sp, x
	ldw sp, y
	ldw 0x12, x
	ldw 0x1234, x
	ldw 0x12, y
	ldw 0x1234, y
	ldw (x), y
	ldw (y), x
	ldw (0x12, x), y
	ldw (0x1234, x), y
	ldw (0x12, y), x
	ldw (0x12, sp), x
	ldw (0x12, sp), y
	cpw x, #0x1234
	cpw x, 0x12
	cpw x, 0x1234
	cpw x, (y)
	cpw x, (0x12, y)
	cpw x, (0x1234, y)
	cpw x, (0x12, sp)
	cpw y, #0x1234
	cpw y, 0x12
	cpw y, 0x1234
	cpw y, (x)
	cpw y, (0x12, x)
	cpw y, (0x1234, x)
	addw x, #0x1234
	addw x, 0x1234
	addw x, (0x12, sp)
	addw y, #0x1234
	addw y, 0x1234
	addw y, (0x12, sp)
	addw sp, #0x12
	subw x, #0x1234
	subw x, 0x1234
	subw x, (0x12, sp)
	subw y, #0x1234
	subw y, 0x1234
	subw y, (0x12, sp)
	bset 0x5005, #0
	bset 0x5005, #7
	bres 0x5005, #0
	bres 0x5005, #7
	bcpl 0x5005, #0
	bcpl 0x5005, #7
	bccm 0x5005, #0
	bccm 0x5005, #7
	btjt 0x5005, #0, .
	btjt 0x5005, #7, .
	btjf 0x5005, #0, .
	btjf 0x5005, #7, .
	jra .
	jrc .
	jreq .
	jrf .
	jrh .
	jrih .
	jril .
	jrm .
	jrmi .
	jrnc .
	jrne .
	jrnh .
	jrnm .
	jrnv .
	jrpl .
	jrsge .
	jrsgt .
	jrsle .
	jrslt .
	jrt .
	jruge .
	jrugt .
	jrule .
	jrult .
	jrv .
	callr .
	call 0x1234
	call (x)
	call (0x12, x)
	call (0x1234, x)
	call (y)
	call (0x12, y)
	call (0x1234, y)
	jp 0x1234
	jp (x)
	jp (0x12, x)
	jp (0x1234, x)
	jp (y)
	jp (0x12, y)
	jp (0x1234, y)
	callf 0x123456
	jpf 0x123456
	break
	ccf
	halt
	iret
	nop
	rcf
	ret
	retf
	rim
	rvf
	scf
	sim
	trap
	wfe
	wfi
	push a
	pop a
	push cc
	pop cc
	pushw x
	popw x
	pushw y
	popw y
	push #0x12
	push 0x1234
	pop 0x1234
	mov 0x1234, #0x56
	mov 0x12, 0x34
	mov 0x1234, 0x5678
	exg a, xl
	exg a, yl
	exg a, 0x1234
	exgw x, y
	mul x, a
	mul y, a
	div x, a
	div y, a
	divw x, y
	rlwa x
	rlwa y
	rrwa x
	rrwa y
	ldf a, (0x123456, x)
	ldf a, (0x123456, y)
	ldf (0x123456, x), a
	ldf a, 0x123456
	ldf 0x123456, a
