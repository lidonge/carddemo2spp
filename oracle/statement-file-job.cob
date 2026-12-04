identification division.
program-id. statement-file-job.
environment division.
input-output section.
file-control.
    select requests assign to "REQUESTS"
        organization sequential.
    select replies assign to "REPLIES"
        organization sequential.
data division.
file section.
fd requests.
01 request-bytes pic x(1040).
fd replies.
01 reply-bytes pic x(1002).
working-storage section.
01 area-bytes.
   05 file-name pic x(8).
   05 file-operation pic x.
   05 file-status-code pic x(2).
   05 key-data pic x(25).
   05 key-length pic s9(4).
   05 record-data pic x(1000).
01 at-end-of-requests pic 9 value 0.
procedure division.
    open input requests
    open output replies
    perform until at-end-of-requests = 1
        read requests
            at end move 1 to at-end-of-requests
            not at end
                move request-bytes to area-bytes
                call 'CBSTM03B' using area-bytes
                move file-status-code to reply-bytes(1:2)
                move record-data to reply-bytes(3:1000)
                write reply-bytes
        end-read
    end-perform
    close replies requests
    goback.
