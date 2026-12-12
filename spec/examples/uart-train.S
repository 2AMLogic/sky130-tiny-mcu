    .text
    .globl _start
_start:
    lui   t0, 0x40000       # UART base. The host holds RX idle until this loop.
wait_low:
    lw    t1, 4(t0)
    andi  t1, t1, 1         # Synchronized RX level
    bnez  t1, wait_low
    lw    t2, 0x100(t0)     # Start of the 0x80 training byte (LSB first)
wait_high:
    lw    t1, 4(t0)
    andi  t1, t1, 1
    beqz  t1, wait_high
    lw    t4, 0x100(t0)     # Rising edge after eight low bit periods
    sw    t4, 0x104(t0)     # Make the first timer IRQ pending
    sub   t1, t4, t2        # Unsigned elapsed ticks across COUNT wrap
    .ifdef FIXED_DIVISOR
    addi  t1, zero, FIXED_DIVISOR  # Control uses the ideal host bit period
    .else
    srli  t1, t1, 3         # Measured cycles per bit
    .endif
    sw    t1, 8(t0)

    addi  t1, zero, %lo(timer_irq)  # Entire image links below 0x70
    csrw  mtvec, t1
    li    t3, 8192
    li    t1, 0x80
    csrw  mie, t1
    csrsi mstatus, 8
poll:
    lw    t1, 4(t0)
    andi  t1, t1, 2
    beqz  t1, poll
    lw    a0, 0(t0)         # Consume one byte. Bench observes acknowledged reads.
    j     poll
timer_irq:
    lw    t4, 0x100(t0)
    add   t4, t4, t3
    sw    t4, 0x104(t0)
    mret
