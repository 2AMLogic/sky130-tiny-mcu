.globl _start
_start:
    lui x30, 0x40000
    lw x29, 0x100(x30)
    li x28, 4096
again:
    lw x31, 0x100(x30)
    sub x31, x31, x29
    bltu x31, x28, again
    li x31, 91
    sw x31, 0x200(x30)
done:
    j done
