identification division.
program-id. CSUTLDTC-DRIVER.
data division.
working-storage section.
01 request.
    02 request-date pic x(10).
    02 request-mask pic x(10).
01 reply pic x(80).
procedure division.
    accept request
    call "CSUTLDTC" using request-date request-mask reply
    display reply
    goback.
