ENTRY(_start)
MEMORY {
    firmware (rwx) : ORIGIN = 0, LENGTH = 112
}
SECTIONS {
    .text   : { *(.text*) }                    > firmware
    .rodata : { *(.rodata*) *(.srodata*) }     > firmware
    .data   : { *(.data*) *(.sdata*) }         > firmware
    .bss    : { *(.bss*) *(.sbss*) *(COMMON) } > firmware
}
