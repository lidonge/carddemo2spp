package free.carddemo.oracle;

import free.cobol2java.java.MutableValue;
import java.lang.reflect.Field;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * In-memory WebSphere MQ boundary for COPAUA0C. Requests come from the case fixture; replies are
 * captured for comparison. Failure injection mirrors MQ completion/reason pairs.
 */
public final class Mq {
    public static final int MQCC_OK = 0, MQCC_FAILED = 2, MQRC_NO_MSG_AVAILABLE = 2033, MQRC_TRUNCATED_MSG_FAILED = 2080;

    private static final Deque<Map<String, String>> REQUESTS = new ArrayDeque<>();
    public static final List<Map<String, String>> REPLIES = new ArrayList<>();
    private static int[] openFail, putFail, closeFail;
    private static Map<Integer, int[]> getFail = new LinkedHashMap<>();
    private static int getCount;
    public static boolean opened;
    public static boolean closed;

    private Mq() {}

    @SuppressWarnings("unchecked")
    public static void reset(List<Object> messages, Map<String, Object> inject) {
        REQUESTS.clear();
        REPLIES.clear();
        getFail.clear();
        getCount = 0;
        opened = closed = false;
        openFail = putFail = closeFail = null;
        for (Object m : messages) {
            Map<String, String> msg = new LinkedHashMap<>();
            if (m instanceof Map<?, ?> map) {
                msg.put("data", String.valueOf(map.get("data")));
                msg.put("correlid", map.get("correlid") == null ? "" : String.valueOf(map.get("correlid")));
                msg.put("replyq", map.get("replyq") == null ? "" : String.valueOf(map.get("replyq")));
            } else {
                msg.put("data", String.valueOf(m));
                msg.put("correlid", "");
                msg.put("replyq", "");
            }
            REQUESTS.add(msg);
        }
        if (inject != null) {
            openFail = pair(inject.get("open"));
            putFail = pair(inject.get("put"));
            closeFail = pair(inject.get("close"));
            Object g = inject.get("get");
            if (g instanceof Map<?, ?> gm) {
                for (Map.Entry<?, ?> e : gm.entrySet()) getFail.put(Integer.valueOf(String.valueOf(e.getKey())), pair(e.getValue()));
            }
        }
    }

    @SuppressWarnings("unchecked")
    private static int[] pair(Object o) {
        if (!(o instanceof List<?> l)) return null;
        return new int[] {Integer.parseInt(String.valueOf(l.get(0))), Integer.parseInt(String.valueOf(l.get(1)))};
    }

    private static void rc(Object comp, Object reason, int c, int r) {
        ((MutableValue<Integer>) comp).set(c);
        ((MutableValue<Integer>) reason).set(r);
    }

    /** MQOPEN(hconn, od, options, hobj, compcode, reason) */
    public static void mqopen(Object... a) {
        if (openFail != null) { rc(a[4], a[5], openFail[0], openFail[1]); return; }
        ((MutableValue<Integer>) a[3]).set(1);
        opened = true;
        rc(a[4], a[5], MQCC_OK, 0);
    }

    /** MQGET(hconn, hobj, md, gmo, buflen, buffer, datalen, compcode, reason) */
    @SuppressWarnings("unchecked")
    public static void mqget(Object... a) throws Exception {
        getCount++;
        int[] injected = getFail.get(getCount);
        if (injected != null) { rc(a[7], a[8], injected[0], injected[1]); return; }
        Map<String, String> msg = REQUESTS.peekFirst();
        if (msg == null) { rc(a[7], a[8], MQCC_FAILED, MQRC_NO_MSG_AVAILABLE); return; }
        int bufflen = ((MutableValue<Integer>) a[4]).get();
        String data = msg.get("data");
        MutableValue<String> buffer = (MutableValue<String>) a[5];
        ((MutableValue<Integer>) a[6]).set(data.length());
        if (data.length() > bufflen) { rc(a[7], a[8], MQCC_FAILED, MQRC_TRUNCATED_MSG_FAILED); return; }
        REQUESTS.pollFirst();
        String old = buffer.get();
        buffer.set(data + old.substring(Math.min(data.length(), old.length())));
        Object md = a[2];
        setFixed(md, "mqmdCorrelid", msg.get("correlid"));
        setFixed(md, "mqmdReplytoq", msg.get("replyq"));
        rc(a[7], a[8], MQCC_OK, 0);
    }

    /** MQPUT1(hconn, od, md, pmo, buflen, buffer, compcode, reason) */
    @SuppressWarnings("unchecked")
    public static void mqput1(Object... a) throws Exception {
        if (putFail != null) { rc(a[6], a[7], putFail[0], putFail[1]); return; }
        int len = ((MutableValue<Integer>) a[4]).get();
        String buffer = ((MutableValue<String>) a[5]).get();
        Map<String, String> reply = new LinkedHashMap<>();
        reply.put("queue", String.valueOf(get(a[1], "mqodObjectname")).stripTrailing());
        reply.put("correlid", String.valueOf(get(a[2], "mqmdCorrelid")));
        reply.put("data", buffer.substring(0, Math.min(len, buffer.length())));
        REPLIES.add(reply);
        rc(a[6], a[7], MQCC_OK, 0);
    }

    /** MQCLOSE(hconn, hobj, options, compcode, reason) */
    public static void mqclose(Object... a) {
        if (closeFail != null) { rc(a[3], a[4], closeFail[0], closeFail[1]); return; }
        closed = true;
        rc(a[3], a[4], MQCC_OK, 0);
    }

    private static Object get(Object o, String name) throws Exception {
        Field f = o.getClass().getDeclaredField(name);
        f.setAccessible(true);
        return f.get(o);
    }

    private static void setFixed(Object o, String name, String value) throws Exception {
        Field f = o.getClass().getDeclaredField(name);
        f.setAccessible(true);
        int w = ((String) f.get(o)).length();
        String pad = name.equals("mqmdCorrelid") ? "\0" : " ";
        f.set(o, value.length() >= w ? value.substring(0, w) : value + pad.repeat(w - value.length()));
    }
}
