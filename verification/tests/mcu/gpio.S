# GPIO contact loop from decision 0007: mirror GPIO0 (pin 3) on GPIO3 (pin 6).
    .globl _start
_start:
    lui  x30, 0x40000
    addi x30, x30, 0x200    # GPIO base
    addi x31, zero, 8
    sw   x31, 4(x30)        # OE: GPIO3 output
poll:
    lw   x31, 8(x30)        # synchronized inputs
    andi x31, x31, 1        # GPIO0
    slli x31, x31, 3
    sw   x31, 0(x30)        # OUT
    jal  zero, poll
