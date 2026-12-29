# Boot block synthesis requests

`klt synthesize` requests for `rtl/boot/`, mapped to SKY130 HD at
`tt_025C_1v80`, following `../smoke/synth.json`. `synth-boot_top.json` is the
whole block; the other three give its parts on their own. They are run and
recorded by `verification/tools/record_boot.py`. Synthesis only: no
placement, routing or timing claim.
