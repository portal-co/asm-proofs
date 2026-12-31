#: fn add [a, b]
#:   in     x0: int(a), x1: int(b)
#:   out    x0: int(a + b)
#:   stack  0
	.text
	.globl add
	.p2align 2
	.type add,@function
add:
	add x0, x0, x1
	ret
	.size add, .-add
	.section ".note.GNU-stack","",@progbits
