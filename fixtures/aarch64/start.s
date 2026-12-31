// Test harness only. The safe-assembly proof covers add inside the final ELF.
	.text
	.globl _start
	.p2align 2
	.type _start,@function
_start:
	mov x0, #3
	mov x1, #4
	bl add
	cmp x0, #7
	b.ne .Lfailure

	mov w0, #4              // SYS_WRITE0
	adr x1, .Lpass
	hlt #0xf000
	b .Lexit

.Lfailure:
	mov w0, #4              // SYS_WRITE0
	adr x1, .Lfailure_text
	hlt #0xf000

.Lexit:
	mov w0, #32             // SYS_EXIT_EXTENDED
	adr x1, .Lexit_block
	hlt #0xf000

.Lpass:
	.asciz "PASS: add(3,4)=7\n"
.Lfailure_text:
	.asciz "FAIL: add(3,4)!=7\n"
	.p2align 3
.Lexit_block:
	.xword 0x20026          // ADP_Stopped_ApplicationExit
	.xword 0                // successful test-harness exit
	.size _start, .-_start
	.section ".note.GNU-stack","",@progbits
