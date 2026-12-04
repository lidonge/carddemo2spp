identification division.
program-id. interest-job.
data division.
working-storage section.
01 job-parm.
   05 parm-length pic s9(4) comp value 10.
   05 parm-date pic x(10).
procedure division.
   accept parm-date from environment "CARDEMO_JOB_DATE"
   call "CBACT04C" using job-parm
   goback.
