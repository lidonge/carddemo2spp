package free.carddemo.external;

import free.carddemo.oracle.Mq;
import free.cobol2java.java.IService;

/** WebSphere MQ Mqclose stub backed by the oracle in-memory queues. */
public class Mqclose implements IService {
    @Override
    public Object execute(Object... args) {
        try {
            Mq.mqclose(args);
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        return null;
    }
}
