# Accesses the CPU must see as zero reads and discarded writes, followed by a
# report over the mapped UART. x31 holds a sentinel: byte address 0x80 is the
# physical home of x31 in the shared array, and 0x100 aliases firmware byte 0.
# The report byte is 0x3C only if every rejected read returned zero and x31
# survived.
    .globl _start
_start:
    addi x31, zero, 0x5a5   # sentinel
    lui  x5, 0x40000        # peripheral base
    addi x6, zero, -1       # write data
    sw   x6, 0x70(zero)     # first protected byte
    lw   x7, 0x70(zero)
    sw   x6, 0x80(zero)     # RF region
    lw   x8, 0x80(zero)
    or   x7, x7, x8
    sw   x6, 0x100(zero)    # alias of byte 0
    lw   x8, 0x100(zero)
    or   x7, x7, x8
    sw   x6, 0x0c(x5)       # unimplemented peripheral word
    lw   x8, 0x0c(x5)
    or   x7, x7, x8
    lui  x9, 0x40001        # just above the peripheral window
    sw   x6, 8(x9)          # alias of DIVISOR
    lw   x8, 8(x9)
    or   x7, x7, x8
    xori x8, x31, 0x5a5     # zero if the sentinel survived
    or   x7, x7, x8
    sltu x7, zero, x7
    addi x7, x7, 0x3c
    addi x6, zero, 64
    sw   x6, 8(x5)          # DIVISOR
    addi x6, zero, 1
    sw   x6, 0x20c(x5)      # PINMUX[0]
    sw   x7, 0(x5)          # TX is idle after reset
done:
    jal  zero, done
