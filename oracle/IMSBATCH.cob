identification division.
program-id. IMSBATCH.
*> Oracle stand-in for the IMS region controller (DFSRRC00) of the CardDemo pending-authorization
*> batch jobs. It loads the DL/I shim database (oracle/CBLTDLI.c), passes the PSB's PCB list to the
*> program's main entry and writes the database after-image when the program returns.
*>   PAUTBUNL (PAUDBUNL, DLI, CMPAT=NO): DB PCB
*>   DLIGSAMP (DBUNLDGS, DLI, CMPAT=NO): DB PCB, GSAM PASFLDBD, GSAM PADFLDBD
*>   PSBPAUTB (PAUDBLOD and CBPAUP0C, BMP): I/O PCB, DB PCB
data division.
working-storage section.
01 program-name pic x(8).
01 saved-rc pic s9(9) comp-5.
01 open-call pic x(4) value 'ZINI'.
01 close-call pic x(4) value 'ZEND'.
01 io-pcb pic x(100).
01 db-pcb pic x(291).
01 root-gsam-pcb pic x(136).
01 child-gsam-pcb pic x(291).
procedure division.
    accept program-name from environment 'IMS_PROGRAM'
    move spaces to io-pcb db-pcb root-gsam-pcb child-gsam-pcb
    move 'IOPCB   ' to io-pcb(1:8)
    move 'DBPAUTP0' to db-pcb(1:8)
    move 'PASFLDBD' to root-gsam-pcb(1:8)
    move 'PADFLDBD' to child-gsam-pcb(1:8)
    call 'CBLTDLI' using open-call
    evaluate program-name
        when 'PAUDBUNL'
            call program-name using db-pcb
        when 'DBUNLDGS'
            call program-name using db-pcb root-gsam-pcb child-gsam-pcb
        when other
            call program-name using io-pcb db-pcb
    end-evaluate
    move return-code to saved-rc
    call 'CBLTDLI' using close-call
    move saved-rc to return-code
    stop run.
