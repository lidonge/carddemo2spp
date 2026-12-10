identification division.
program-id. MVSWAIT.
*> Oracle shim for the public MVSWAIT assembler (app/asm/MVSWAIT.asm). The original loads the
*> caller fullword into an STIMER BINTVL wait (hundredths of a second); the shim reports the
*> same fullword instead of waiting, so the job-level difftest sees the requested interval.
data division.
linkage section.
01 delay pic 9(8) comp.
procedure division using delay.
    display "MVSWAIT " delay
    goback.
