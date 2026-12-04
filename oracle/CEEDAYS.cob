identification division.
program-id. CEEDAYS.
data division.
working-storage section.
01 calendar-date.
    02 calendar-year pic 9(4).
    02 calendar-month pic 99.
    02 calendar-day pic 99.
01 test-date pic 9(8).
linkage section.
01 input-date.
    02 input-length pic s9(4) binary.
    02 input-text pic x(10).
01 mask-argument.
    02 mask-length pic s9(4) binary.
    02 mask-text pic x(10).
01 lilian-date pic s9(9) binary.
01 feedback.
    02 feedback-severity pic s9(4) binary.
    02 feedback-code pic s9(4) binary.
    02 feedback-tail pic x(8).
procedure division using input-date mask-argument lilian-date feedback.
    move low-values to feedback
    move 0 to lilian-date
    move 3 to feedback-severity
    evaluate true
        when mask-length >= 8 and mask-text(1:8) = 'YYYYMMDD'
            evaluate true
                when input-length < 8
                    move 2507 to feedback-code
                when input-text(1:8) is not numeric
                    move 2520 to feedback-code
                when other
                    move input-text(1:8) to calendar-date
                    perform validate-calendar
            end-evaluate
        when mask-length not = 10 or mask-text not = 'YYYY-MM-DD'
            move 2518 to feedback-code
        when input-length < 10
            move 2507 to feedback-code
        when input-text(1:4) is not numeric or
             input-text(6:2) is not numeric or
             input-text(9:2) is not numeric or
             input-text(5:1) not = '-' or input-text(8:1) not = '-'
            move 2520 to feedback-code
        when other
            move input-text(1:4) to calendar-year
            move input-text(6:2) to calendar-month
            move input-text(9:2) to calendar-day
            perform validate-calendar
    end-evaluate
    if feedback-code = 0
        move 0 to feedback-severity
    else
        move x'59C3C5C500000000' to feedback-tail
    end-if
    goback.

validate-calendar.
    evaluate true
        when calendar-year = 0
            move 2521 to feedback-code
        when calendar-month < 1 or calendar-month > 12
            move 2517 to feedback-code
        when other
            move calendar-date to test-date
            *> Shift old dates five Gregorian cycles for GnuCOBOL's
            *> calendar intrinsic, which starts at 1601.
            if calendar-year < 1601
                add 20000000 to test-date
            end-if
            evaluate true
                when function test-date-yyyymmdd(test-date) not = 0
                    move 2508 to feedback-code
                when calendar-date < '15821015'
                    move 2513 to feedback-code
            end-evaluate
    end-evaluate.
