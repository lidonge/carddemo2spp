package free.carddemo.external;

import free.carddemo.oracle.Dli;
import free.cobol2java.java.IService;

/** IMS DL/I call interface backed by the oracle in-memory H2 hierarchy. */
public class Cbltdli implements IService {
    @Override
    public Object execute(Object... args) {
        try {
            return Dli.execute(args);
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }
}
