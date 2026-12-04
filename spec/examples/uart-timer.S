    .ifndef DIVISOR
    .set  DIVISOR, 1600     # Clocks per bit: 10,000 baud at 16 MHz (count-and-sum application)
    .endif
    .text
    .globl _start
_start:
    lui   t0, 0x40000       # Peripheral window, shared read-only with the ISR
    li    t1, DIVISOR       # Test stimulus: system clocks per bit
    sw    t1, 8(t0)         # UART DIVISOR
    li    a0, 0             # Received byte count
    li    a1, 0             # Sum of received bytes, modulo 2^32

    la    t1, timer_irq
    csrw  mtvec, t1         # Direct mode, word-aligned handler
    li    t3, 8192          # Schedule the next IRQ 8192 ticks after sampling COUNT
    lw    t4, 0x100(t0)
    add   t4, t4, t3
    sw    t4, 0x104(t0)     # Arm COMPARE before enabling interrupts
    li    t1, 0x80
    csrw  mie, t1           # MTIE
    csrsi mstatus, 8        # MIE

poll:
    lw    t1, 4(t0)         # STATUS reads preserve the pending byte
    andi  t1, t1, 2         # RX ready
    beqz  t1, poll
    lw    t2, 0(t0)         # DATA read acknowledges the byte
    andi  t2, t2, 255
    addi  a0, a0, 1
    add   a1, a1, t2
    j     poll

timer_irq:
    lw    t4, 0x100(t0)     # t4 is private to the ISR after IRQs are enabled
    add   t4, t4, t3
    sw    t4, 0x104(t0)
    mret
