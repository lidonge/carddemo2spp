identification division.
program-id. CEE3ABD.
data division.
linkage section.
01 abend-code pic s9(9) binary.
01 timing pic s9(9) binary.
procedure division using abend-code timing.
   if number-of-call-parameters > 0
       display "CEE3ABD=" abend-code upon syserr
   else
       display "CEE3ABD=no-code" upon syserr
   end-if
   move 99 to return-code
   stop run.
