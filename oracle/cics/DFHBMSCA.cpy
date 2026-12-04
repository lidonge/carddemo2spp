      * Minimal stand-in for the CICS-supplied DFHBMSCA copybook.
      * Written for the CardDemo online trial; screen attributes are
      * out of scope, the values only need to be distinct.
       01  DFHBMSCA.
           02  DFHBMPRF  PIC X  VALUE '-'.
           02  DFHBMASB  PIC X  VALUE '8'.
           02  DFHBMBRY  PIC X  VALUE 'H'.
           02  DFHBMDAR  PIC X  VALUE '<'.
           02  DFHBMFSE  PIC X  VALUE 'A'.
           02  DFHRED    PIC X  VALUE '2'.
           02  DFHDFCOL  PIC X  VALUE LOW-VALUE.
