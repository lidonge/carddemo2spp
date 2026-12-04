identification division.
program-id. COBDATFT.
data division.
linkage section.
01 date-conversion.
   05 input-type pic x.
   05 input-date pic x(20).
   05 output-type pic x.
   05 output-date pic x(20).
   05 error-message pic x(38).
procedure division using date-conversion.
    *> CBACT01C only uses the VALIDIN2 path with output type 2.
    if input-type not = "2" or output-type not = "2"
        display "Unsupported COBDATFT mode" upon syserr
        move 2 to return-code
        stop run
    end-if
    move input-date(1:4) to output-date(1:4)
    move input-date(6:2) to output-date(5:2)
    move input-date(9:2) to output-date(7:2)
    move 0 to return-code
    goback.
