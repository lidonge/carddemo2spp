identification division.
program-id. CEE3ABD.
data division.
linkage section.
01 abend-code pic s9(9) binary.
01 timing pic s9(9) binary.
procedure division using abend-code timing.
   display "CEE3ABD=" abend-code upon syserr
   move 99 to return-code
   stop run.
