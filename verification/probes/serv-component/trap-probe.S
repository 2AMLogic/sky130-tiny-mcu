# CSR-free probe: what does the WITH_CSR=0 build do at ECALL, EBREAK and
# misaligned accesses? Uses no CSR instruction and no trap handler, so the
# program reaches the instruction under test by construction (unlike the
# stock privilege programs, which leave through their trap-setup code first).
# Select one case with -DCASE_<name>=1. Output goes to the simulator
# signature port (0x80000000, one byte per store); the program ends with a
# write to the halt port (0x90000000).
#   'a' is printed before the instruction under test, 'b' after it, so 'ab'
#   means execution continued at the next instruction (no trap taken).
        .option norvc
        .section .text.init
        .globl  _start
_start:
        li      s0, 0x80000000
        li      s1, 0x100               # scratch data: [0x100]=0x04030201 [0x104]=0x08070605
#ifdef CASE_lh_off1_neg
        li      t0, 0x04ff0201          # bit 15 of the halfword at +1 is set
#else
        li      t0, 0x04030201
#endif
        sw      t0, 0(s1)
        li      t0, 0x08070605
        sw      t0, 4(s1)
        li      t0, 'a'
        sb      t0, 0(s0)
#ifdef CASE_ecall
        ecall
#endif
#ifdef CASE_ebreak
        ebreak
#endif
#ifdef CASE_lw_off1
        lw      a0, 1(s1)
#endif
#ifdef CASE_lw_off2
        lw      a0, 2(s1)
#endif
#ifdef CASE_lh_off1
        lh      a0, 1(s1)
#endif
#ifdef CASE_lh_off1_neg
        lh      a0, 1(s1)
#endif
#ifdef CASE_lh_off3
        lh      a0, 3(s1)
#endif
#ifdef CASE_sw_off1
        li      a0, 0xa1b2c3d4
        sw      a0, 1(s1)
#endif
#ifdef CASE_sh_off1
        li      a0, 0xa1b2c3d4
        sh      a0, 1(s1)
#endif
#ifdef CASE_sh_off3
        li      a0, 0xa1b2c3d4
        sh      a0, 3(s1)
#endif
#ifdef CASE_jal_off2
        jal     ra, target2
#endif
#ifdef CASE_jalr_off2
        la      a0, target2
        jalr    ra, 0(a0)
#endif
#ifdef CASE_beq_off2
        beq     x0, x0, target2
#endif
# Controls for the three jumps: the same kind of misaligned jump, but the word
# the memory returns for it (at ctl_base) jumps on to an aligned address.
#ifdef CASE_jal_off2_ctl
        la      a1, ctl_cont
        jal     ra, ctl_base + 2
#endif
#ifdef CASE_jalr_off2_ctl
        la      a1, ctl_cont
        la      a0, ctl_base + 2
        jalr    ra, 0(a0)
#endif
#ifdef CASE_beq_off2_ctl
        la      a1, ctl_cont
        beq     x0, x0, ctl_base + 2
#endif
        li      t0, 'b'
        sb      t0, 0(s0)
# Dump a0 (last loaded value) then the two scratch words, little-endian bytes.
        li      t1, 4
1:      sb      a0, 0(s0)
        srli    a0, a0, 8
        addi    t1, t1, -1
        bnez    t1, 1b
        li      t1, 8
        mv      t2, s1
2:      lb      t0, 0(t2)
        sb      t0, 0(s0)
        addi    t2, t2, 1
        addi    t1, t1, -1
        bnez    t1, 2b
halt:   li      t0, 0x90000000
        sw      x0, 0(t0)
        j       halt
# A 32-bit instruction at address == 2 (mod 4): the target of the jumps.
        .balign 4
        .half   0x0013                  # filler halfword (low half of a nop)
target2:
        li      t0, 't'
        sb      t0, 0(s0)
        j       halt
# Assembled only for the *_ctl cases, so the other images are unchanged.
#if defined(CASE_jal_off2_ctl) || defined(CASE_jalr_off2_ctl) || defined(CASE_beq_off2_ctl)
        .balign 4
ctl_base:
        jr      a1
ctl_cont:
        li      t0, 't'
        sb      t0, 0(s0)
        j       halt
#endif
