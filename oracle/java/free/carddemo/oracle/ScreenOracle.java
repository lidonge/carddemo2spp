package free.carddemo.oracle;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import free.carddemo.models.Cipaudty;
import free.carddemo.models.Cipausmy;
import free.cobol2java.java.CellValue;
import free.cobol2java.java.CicsEib;
import free.cobol2java.java.CicsRuntime;
import free.cobol2java.java.CobolGroup;
import free.cobol2java.java.MutableValue;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Oracle driver for the pseudo-conversational CICS screens (COPAUS0C, COPAUS1C). A case is a series of
 * terminal interactions: each step supplies an AID key and typed map fields; the COMMAREA returned by
 * one step feeds the next, exactly as EXEC CICS RETURN TRANSID COMMAREA does.
 * Usage: ScreenOracle PROGRAM (one JSON case per stdin line, one @RESULT line per case).
 */
public final class ScreenOracle {
    static final ObjectMapper JSON = new ObjectMapper();
    static final Map<String, String> AIDS = Map.of("ENTER", "^", "PF3", "3", "PF7", "7", "PF8", "8", "PF5", "5",
            "PF12", "@", "OTHER", "A", "CLEAR", "_");

    @SuppressWarnings("unchecked")
    static List<Map<String, Object>> list(Map<String, Object> c, String key) {
        Object v = c.get(key);
        return v == null ? List.of() : (List<Map<String, Object>>) v;
    }

    static Object newInstance(Class<?> type) throws Exception {
        Constructor<?> k = type.getDeclaredConstructor();
        k.setAccessible(true);
        return k.newInstance();
    }

    /** Record class of a copybook the program includes; programs without it never read the file. */
    static java.util.function.Supplier<Object> model(String name) {
        return () -> {
            try {
                return newInstance(Class.forName("free.carddemo.models." + name));
            } catch (Exception e) {
                throw new IllegalStateException(e);
            }
        };
    }

    @SuppressWarnings("unchecked")
    static Map<String, Object> run(String program, Map<String, Object> c) throws Exception {
        Runtime.resetCase();
        Runtime.clockSeconds = c.get("clock") == null ? 1796515200L : Long.parseLong(String.valueOf(c.get("clock")));
        Runtime.fraudResponse = (Map<String, Object>) c.get("fraud");
        Map<String, String> forced = new LinkedHashMap<>();
        Map<String, Object> dliFail = (Map<String, Object>) c.get("dliFail");
        if (dliFail != null) dliFail.forEach((k, v) -> forced.put(k, String.valueOf(v)));
        Dli.reset(forced);
        for (Map<String, Object> s : list(c, "summaries")) Dli.seed("PAUTSUM0", s, new Cipausmy());
        for (Map<String, Object> d : list(c, "details")) Dli.seed("PAUTDTL1", d, new Cipaudty());
        Runtime.MapRepo xref = Runtime.register("CXACAIX", model("Cvact03y"));
        Runtime.MapRepo acct = Runtime.register("ACCTDAT", model("Cvact01y"));
        Runtime.MapRepo cust = Runtime.register("CUSTDAT", model("Cvcus01y"));
        for (Map<String, Object> r : list(c, "xrefs")) xref.put(String.format("%011d", Long.parseLong(String.valueOf(r.get("xrefAcctId")))), r);
        for (Map<String, Object> r : list(c, "accounts")) acct.put(String.format("%011d", Long.parseLong(String.valueOf(r.get("acctId")))), r);
        for (Map<String, Object> r : list(c, "customers")) cust.put(String.format("%09d", Long.parseLong(String.valueOf(r.get("custId")))), r);
        Map<String, Object> files = (Map<String, Object>) c.get("fileFail");
        if (files != null) {
            files.forEach((k, v) -> {
                List<Object> p = (List<Object>) v;
                Runtime.MapRepo target = k.equals("CXACAIX") ? xref : k.equals("ACCTDAT") ? acct : cust;
                target.failWith(Integer.parseInt(String.valueOf(p.get(0))), Integer.parseInt(String.valueOf(p.get(1))));
            });
        }

        Class<?> type = Class.forName("free.carddemo." + program.substring(0, 1) + program.substring(1).toLowerCase());
        Class<?> commareaType = Class.forName(type.getName() + "$CarddemoCommarea_Ext");
        Method procedure = null;
        for (Method m : type.getMethods()) if (m.getName().equals("procedure")) procedure = m;

        Map<String, Object> commarea = null;
        if (c.get("commarea") != null) {
            Object obj = newInstance(commareaType);
            List<String> missing = Reflect.fill(obj, (Map<String, Object>) c.get("commarea"));
            if (!missing.isEmpty()) throw new IllegalArgumentException("unknown commarea fields " + missing);
            commarea = Reflect.dump(obj);
        }
        List<Map<String, Object>> stepResults = new ArrayList<>();
        String error = null;
        for (Map<String, Object> step : list(c, "steps")) {
            Runtime.XCTL.clear();
            Dli.CALLS.clear();
            List<String> eventsBefore = new ArrayList<>(Runtime.EVENTS);
            Object[] args = new Object[procedure.getParameterCount()];
            Class<?>[] types = procedure.getParameterTypes();
            Object map = null, rsp = null;
            int ref = 0;
            for (int i = 0; i < types.length; i++) {
                String name = types[i].getSimpleName();
                if (name.equals("Dfhcommarea")) {
                    args[i] = newInstance(types[i]);
                } else if (types[i] == free.cobol2java.java.CobolReference.class) {
                    int[] widths = {2, 4, 8, 8};
                    args[i] = ref < 4 ? new MutableValue<>(" ".repeat(widths[ref]), " ".repeat(widths[ref])) : new MutableValue<>(0, 0);
                    ref++;
                } else if (name.matches("Copau[01]ai")) {
                    map = newInstance(types[i]);
                    CellValue cells = (CellValue) map.getClass().getField(name.toLowerCase()).get(map);
                    int width = cells.$cobolBytes().length;
                    cells.characters(0, width, free.cobol2java.java.CobolConstant.LOW_VALUES, false);
                    Map<String, Object> typed = (Map<String, Object>) step.get("set");
                    if (typed != null) {
                        for (Map.Entry<String, Object> e : typed.entrySet()) {
                            String[] at = e.getKey().split(":");
                            int off = Integer.parseInt(at[0]), len = Integer.parseInt(at[1]);
                            String text = String.valueOf(e.getValue());
                            text = text.length() >= len ? text.substring(0, len) : text + " ".repeat(len - text.length());
                            cells.characters(off, len, text, false);
                        }
                    }
                    args[i] = map;
                } else if (name.endsWith("ServiceRsp")) {
                    rsp = newInstance(types[i]);
                    args[i] = rsp;
                } else {
                    args[i] = newInstance(types[i]);
                }
            }
            int length = commarea == null ? 0 : 1;
            Runtime.pendingCommarea = commarea;
            String aid = AIDS.getOrDefault(String.valueOf(step.getOrDefault("aid", "ENTER")), String.valueOf(step.get("aid")));
            Method call = procedure;
            Throwable[] thrown = new Throwable[1];
            Runnable body = () -> {
                try {
                    call.invoke(program(type), args);
                } catch (java.lang.reflect.InvocationTargetException e) {
                    if (!(e.getCause() instanceof Runtime.TaskReturn)) thrown[0] = e.getCause();
                } catch (Exception e) {
                    thrown[0] = e;
                }
            };
            new CicsEib(length, aid).run(body);
            Map<String, Object> out = new LinkedHashMap<>();
            if (thrown[0] != null) {
                out.put("error", thrown[0].getClass().getSimpleName() + ": " + thrown[0].getMessage());
                error = String.valueOf(out.get("error"));
            }
            Field retBytes = rsp.getClass().getField("returnBytes");
            byte[] bytes = (byte[]) retBytes.get(rsp);
            out.put("map", bytes == null ? null : new String(bytes, java.nio.charset.StandardCharsets.UTF_8));
            try {
                out.put("resp", rsp.getClass().getField("wsRespCd").get(rsp));
            } catch (NoSuchFieldException e) {
                out.put("resp", null);
            }
            out.put("xctl", Runtime.XCTL.isEmpty() ? null : new ArrayList<>(Runtime.XCTL));
            CicsRuntime.ReturnRequest back = CicsRuntime.peekLastReturnRequest();
            CicsRuntime.clearReturnRequests();
            out.put("returned", back != null);
            if (back != null) {
                commarea = Reflect.dump(back.commarea());
                out.put("transid", back.transid());
                out.put("commarea", Reflect.dump(back.commarea()));
            } else if (!Runtime.XCTL.isEmpty()) {
                commarea = null;
            }
            out.put("dli", new ArrayList<>(Dli.CALLS));
            List<String> events = new ArrayList<>(Runtime.EVENTS);
            out.put("events", events.subList(Math.min(eventsBefore.size(), events.size()), events.size()));
            out.put("pcbStatus", dumpStatus(args));
            stepResults.add(out);
            if (back == null) break;
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("error", error);
        result.put("steps", stepResults);
        result.put("database", Dli.dumpAll());
        result.put("tdQueue", Runtime.TD_RECORDS);
        result.put("fraudCalls", Runtime.FRAUD_CALLS);
        return result;
    }

    private static final Map<Class<?>, Object> PROGRAMS = new java.util.HashMap<>();

    /** One program instance per task, like CICS: working storage starts fresh for every invocation. */
    static Object program(Class<?> type) throws Exception {
        return newInstance(type);
    }

    private static String dumpStatus(Object[] args) {
        for (Object a : args) {
            if (a != null && a.getClass().getSimpleName().equals("Pautbpcb")) {
                try {
                    Object inner = a.getClass().getField("pautbpcb").get(a);
                    return String.valueOf(inner.getClass().getField("pautPcbStatus").get(inner));
                } catch (Exception e) {
                    return null;
                }
            }
        }
        return null;
    }

    public static void main(String[] args) throws Exception {
        String program = args[0];
        Runtime.install();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(System.in))) {
            for (String line = in.readLine(); line != null; line = in.readLine()) {
                if (line.isBlank()) continue;
                Map<String, Object> envelope = JSON.readValue(line, new TypeReference<LinkedHashMap<String, Object>>() {});
                @SuppressWarnings("unchecked")
                Map<String, Object> c = (Map<String, Object>) envelope.get("case");
                Map<String, Object> result = run(program, c);
                result.put("name", envelope.get("name"));
                System.out.println("@RESULT " + JSON.writeValueAsString(result));
            }
        }
    }
}
