#: fn unsupported [target]
#:   in     x0: int(target)
#:   out    x0: int
#:   stack  0
	.text
	.globl unsupported
	.p2align 2
	.type unsupported,@function
unsupported:
	br x0
	.size unsupported, .-unsupported
	.section ".note.GNU-stack","",@progbits
