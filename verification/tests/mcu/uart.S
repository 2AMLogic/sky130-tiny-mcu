# Polled UART transmit: select TX on pin 5 and send one known byte.
    .equ DIVISOR, 64        # clocks per bit; test_mcu.py uses the same value
    .equ BYTE, 0xA7
    .globl _start
_start:
    lui  x5, 0x40000        # UART base
    addi x6, zero, DIVISOR
    sw   x6, 8(x5)
    addi x6, zero, 1
    sw   x6, 0x20c(x5)      # PINMUX[0]: UART TX on pin 5
wait:
    lw   x6, 4(x5)          # STATUS
    andi x6, x6, 4          # TX ready
    beqz x6, wait
    addi x6, zero, BYTE
    sw   x6, 0(x5)
done:
    jal  zero, done
