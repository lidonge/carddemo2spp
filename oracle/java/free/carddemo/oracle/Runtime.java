package free.carddemo.oracle;

import com.servpp.sppframe.common.IServiceContainer;
import free.cobol2java.cics.CicsCrudRepository;
import free.cobol2java.cics.DuplicateKeyException;
import free.cobol2java.cics.RecordNotFoundException;
import free.cobol2java.java.AccessStatusSink;
import free.cobol2java.java.CicsCommandStatus;
import free.cobol2java.java.CicsRuntime;
import free.cobol2java.java.IService;
import free.cobol2java.java.CicsTransactionService;
import free.cobol2java.java.ProgramControlService;
import free.cobol2java.java.QueueAccessService;
import free.cobol2java.java.ServiceManager;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.function.Supplier;

/** Minimal CICS runtime for the authorization oracle: files, TD queue, SYNCPOINT, RETURN, clock. */
public final class Runtime {
    private Runtime() {}

    /** CICS RETURN ends the task; the generated helper only leaves one Java frame, so unwind fully. */
    public static final class TaskReturn extends RuntimeException {
        public TaskReturn() { super(null, null, false, false); }
    }

    public static final List<Map<String, Object>> TD_RECORDS = new ArrayList<>();
    public static final List<String> EVENTS = new ArrayList<>();
    public static final List<Map<String, Object>> XCTL = new ArrayList<>();
    public static final List<Map<String, Object>> FRAUD_CALLS = new ArrayList<>();
    public static Map<String, Object> fraudResponse;
    /** COMMAREA handed over by the previous interaction; EXEC CICS RETURN COMMAREA state, as field values. */
    public static Map<String, Object> pendingCommarea;

    public static void restoreCommarea(Object target) {
        if (pendingCommarea != null) Reflect.fill(target, pendingCommarea);
    }

    /** EXEC CICS XCTL: control never returns to the caller; record the target and the COMMAREA passed. */
    public static CicsRuntime.Response<Void> xctl(String program, Object commarea, Integer length) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("program", program.trim());
        row.put("commarea", Reflect.dump(commarea));
        XCTL.add(row);
        EVENTS.add("XCTL " + program.trim());
        throw new TaskReturn();
    }

    /** The linked-to fraud service (COPAUS2C): records the LINK area and applies the case response. */
    private static final IService FRAUD = new IService() {
        @Override public Object invoke(Object... a) { return execute(a); }
        @Override public Object execute(Object... a) {
            Map<String, Object> call = new LinkedHashMap<>();
            call.putAll(Reflect.dump(a[0]));
            FRAUD_CALLS.add(call);
            EVENTS.add("LINK COPAUS2C");
            if (fraudResponse != null) Reflect.fill(a[0], fraudResponse);
            return null;
        }
    };

    public static long clockSeconds = 1796515200L; // 2026-12-06T00:00:00Z

    public static long seconds() { return clockSeconds; }

    /** FUNCTION CURRENT-DATE image (21 characters) for the fixed case clock, UTC. */
    public static String currentDate() {
        return java.time.format.DateTimeFormatter.ofPattern("yyyyMMddHHmmss").format(
                java.time.LocalDateTime.ofEpochSecond(clockSeconds, 0, java.time.ZoneOffset.UTC)) + "00+0000";
    }

    /** In-memory keyed file; records come back as fresh instances of the generated record class. */
    public static final class MapRepo implements CicsCrudRepository<Object, Object> {
        private final String file;
        private final Supplier<Object> factory;
        private final Map<String, Map<String, Object>> rows = new LinkedHashMap<>();
        private int[] fail;

        public MapRepo(String file, Supplier<Object> factory) { this.file = file; this.factory = factory; }

        public void put(String key, Map<String, Object> fields) { rows.put(key.trim(), fields); }
        public void failWith(int resp, int resp2) { fail = new int[] {resp, resp2}; }

        @Override public void write(Object key, Object record) throws DuplicateKeyException { throw new UnsupportedOperationException(file); }
        @Override public void rewrite(Object key, Object record) throws RecordNotFoundException { throw new UnsupportedOperationException(file); }
        @Override public void delete(Object key) throws RecordNotFoundException { throw new UnsupportedOperationException(file); }

        @Override
        public Optional<Object> read(Object key) {
            Map<String, Object> fields = rows.get(String.valueOf(key).trim());
            if (fields == null) return Optional.empty();
            Object rec = factory.get();
            Reflect.fill(rec, fields);
            return Optional.of(rec);
        }

        @Override
        public Object readRecord(String fileName, Object key, boolean update, AccessStatusSink sink) {
            EVENTS.add("READ " + file + " " + String.valueOf(key).trim());
            if (fail != null) { sink.publish(fail[0], fail[1]); return null; }
            Optional<Object> rec = read(key);
            if (rec.isEmpty()) { sink.publish(13, 80); return null; }
            sink.publish(0, 0);
            return rec.get();
        }
    }

    public static MapRepo register(String file, Supplier<Object> factory) {
        MapRepo repo = new MapRepo(file, factory);
        ServiceManager.registerRepository(file, repo);
        ServiceManager.registerRepository(file + " ", repo);
        ServiceManager.registerRepository(file + "  ", repo);
        return repo;
    }

    public static void install() {
        ServiceManager.setServiceContainer(new IServiceContainer() {
            @SuppressWarnings("unchecked")
            @Override public <T> T getService(Class<T> type) {
                if (type == CicsTransactionService.class) return (T) TRANSACTION;
                if (type == ProgramControlService.class) return (T) PROGRAM;
                if (type == QueueAccessService.class) return (T) QUEUES;
                return null;
            }
            @Override public Object getService(String name) { return name != null && name.trim().equals("COPAUS2C") ? FRAUD : null; }
            @Override public String getServiceName(Class<?> type) { return type.getName(); }
        });
    }

    private static final CicsTransactionService TRANSACTION = new CicsTransactionService() {
        @Override public CicsCommandStatus syncpoint() {
            EVENTS.add("SYNCPOINT");
            Dli.syncpoint();
            return new CicsCommandStatus(0, 0);
        }
        @Override public CicsCommandStatus rollback() {
            EVENTS.add("ROLLBACK");
            return new CicsCommandStatus(0, 0);
        }
    };

    private static final ProgramControlService PROGRAM = new ProgramControlService() {
        @Override public void returnToCaller(boolean async, AccessStatusSink sink) {
            EVENTS.add("RETURN");
            throw new TaskReturn();
        }
        @Override public boolean dispatchControlFlow(AccessStatusSink sink) { return false; }
        @Override public void pushHandle() {}
        @Override public void popHandle() {}
    };

    private static final QueueAccessService QUEUES = new QueueAccessService() {
        @Override public void writeTd(Object queue, Object record, Object length, AccessStatusSink sink) {
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("queue", String.valueOf(queue));
            row.putAll(Reflect.dump(record));
            TD_RECORDS.add(row);
            sink.publish(0, 0);
        }
        @Override public Object readTs(Object q, Object item, Object length, AccessStatusSink sink) { sink.publish(26, 0); return null; }
        @Override public void writeTs(Object q, Object rec, Object length, Object rewrite, AccessStatusSink sink) { sink.publish(0, 0); }
        @Override public void deleteTs(Object q, AccessStatusSink sink) { sink.publish(0, 0); }
        @Override public boolean dispatchControlFlow(AccessStatusSink sink) { return false; }
    };

    public static void resetCase() {
        TD_RECORDS.clear();
        EVENTS.clear();
        ServiceManager.clearRepositoryMappings();
        XCTL.clear();
        FRAUD_CALLS.clear();
        fraudResponse = null;
    }
}
