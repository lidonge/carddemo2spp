      * Stand-in for the CICS-supplied DFHBMSCA copybook (attribute bytes).
      * Names and values follow the IBM-documented BMS attribute constants
      * for the subset the CardDemo authorization screens use.
       01  DFHBMSCA.
           02  DFHBMUNP  PIC X  VALUE SPACE.
           02  DFHBMUNN  PIC X  VALUE "&".
           02  DFHBMPRO  PIC X  VALUE "-".
           02  DFHBMPRF  PIC X  VALUE "/".
           02  DFHBMASK  PIC X  VALUE "0".
           02  DFHBMASF  PIC X  VALUE "1".
           02  DFHBMASB  PIC X  VALUE "8".
           02  DFHBMBRY  PIC X  VALUE "H".
           02  DFHBMDAR  PIC X  VALUE "<".
           02  DFHBMFSE  PIC X  VALUE "A".
           02  DFHBMPRF2 PIC X  VALUE "Y".
           02  DFHBLUE   PIC X  VALUE "1".
           02  DFHRED    PIC X  VALUE "2".
           02  DFHPINK   PIC X  VALUE "3".
           02  DFHGREEN  PIC X  VALUE "4".
           02  DFHTURQ   PIC X  VALUE "5".
           02  DFHYELLO  PIC X  VALUE "6".
           02  DFHNEUTR  PIC X  VALUE "7".
           02  DFHDFCOL  PIC X  VALUE LOW-VALUE.
