package free.carddemo.external;

import free.carddemo.oracle.Mq;
import free.cobol2java.java.IService;

/** WebSphere MQ Mqput1 stub backed by the oracle in-memory queues. */
public class Mqput1 implements IService {
    @Override
    public Object execute(Object... args) {
        try {
            Mq.mqput1(args);
        } catch (RuntimeException e) {
            throw e;
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
        return null;
    }
}
