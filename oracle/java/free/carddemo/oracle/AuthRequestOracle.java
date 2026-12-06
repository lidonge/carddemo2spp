package free.carddemo.oracle;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import free.carddemo.Copaua0c;
import free.carddemo.models.Cipaudty;
import free.carddemo.models.Cipausmy;
import free.carddemo.models.Cvact01y;
import free.carddemo.models.Cvact03y;
import free.carddemo.models.Cvcus01y;
import free.carddemo.models.Pautbpcb;
import free.cobol2java.java.MutableValue;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Oracle driver for COPAUA0C: one JSON case per input line, one @RESULT line out. The generated
 * Java program runs unchanged against the in-memory IMS (H2), MQ and CICS file boundaries.
 */
public final class AuthRequestOracle {
    static final ObjectMapper JSON = new ObjectMapper();

    @SuppressWarnings("unchecked")
    static List<Map<String, Object>> list(Map<String, Object> c, String key) {
        Object v = c.get(key);
        return v == null ? List.of() : (List<Map<String, Object>>) v;
    }

    @SuppressWarnings("unchecked")
    static Map<String, Object> run(Map<String, Object> c) throws Exception {
        Runtime.resetCase();
        Runtime.clockSeconds = c.get("clock") == null ? 1796515200L : Long.parseLong(String.valueOf(c.get("clock")));
        Map<String, String> forced = new LinkedHashMap<>();
        Map<String, Object> dliFail = (Map<String, Object>) c.get("dliFail");
        if (dliFail != null) dliFail.forEach((k, v) -> forced.put(k, String.valueOf(v)));
        Dli.reset(forced);
        for (Map<String, Object> s : list(c, "summaries")) Dli.seed("PAUTSUM0", s, new Cipausmy());
        for (Map<String, Object> d : list(c, "details")) Dli.seed("PAUTDTL1", d, new Cipaudty());

        Runtime.MapRepo xref = Runtime.register("CCXREF", Cvact03y::new);
        Runtime.MapRepo acct = Runtime.register("ACCTDAT", Cvact01y::new);
        Runtime.MapRepo cust = Runtime.register("CUSTDAT", Cvcus01y::new);
        for (Map<String, Object> r : list(c, "xrefs")) xref.put(String.valueOf(r.get("xrefCardNum")), r);
        for (Map<String, Object> r : list(c, "accounts")) acct.put(String.format("%011d", Long.parseLong(String.valueOf(r.get("acctId")))), r);
        for (Map<String, Object> r : list(c, "customers")) cust.put(String.format("%09d", Long.parseLong(String.valueOf(r.get("custId")))), r);
        Map<String, Object> files = (Map<String, Object>) c.get("fileFail");
        if (files != null) {
            files.forEach((k, v) -> {
                List<Object> p = (List<Object>) v;
                Runtime.MapRepo target = k.equals("CCXREF") ? xref : k.equals("ACCTDAT") ? acct : cust;
                target.failWith(Integer.parseInt(String.valueOf(p.get(0))), Integer.parseInt(String.valueOf(p.get(1))));
            });
        }
        Mq.reset((List<Object>) c.getOrDefault("messages", List.of()), (Map<String, Object>) c.get("mq"));

        String error = null;
        Copaua0c program = new Copaua0c();
        try {
            program.procedure(new Copaua0c.Dfhcommarea(),
                    new MutableValue<>("  ", "  "), new MutableValue<>("    ", "    "),
                    new MutableValue<>("        ", "        "), new MutableValue<>("        ", "        "),
                    new MutableValue<>(0, 0), new Pautbpcb(),
                    new Copaua0c.DliSsa4_1(), new Copaua0c.DliSsa5_1(), new Copaua0c.DliSsa6_1(),
                    new Copaua0c.DliSsa7_1(), new Copaua0c.DliSsa7_2());
        } catch (Runtime.TaskReturn done) {
            // CICS RETURN
        } catch (Throwable t) {
            error = t.getClass().getSimpleName() + ": " + t.getMessage();
        }
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("error", error);
        out.put("replies", Mq.REPLIES);
        out.put("database", Dli.dumpAll());
        out.put("errorLog", Runtime.TD_RECORDS);
        out.put("dli", new ArrayList<>(Dli.CALLS));
        out.put("events", new ArrayList<>(Runtime.EVENTS));
        out.put("mqOpened", Mq.opened);
        out.put("mqClosed", Mq.closed);
        return out;
    }

    public static void main(String[] args) throws Exception {
        Runtime.install();
        try (BufferedReader in = new BufferedReader(new InputStreamReader(System.in))) {
            for (String line = in.readLine(); line != null; line = in.readLine()) {
                if (line.isBlank()) continue;
                Map<String, Object> envelope = JSON.readValue(line, new TypeReference<LinkedHashMap<String, Object>>() {});
                @SuppressWarnings("unchecked")
                Map<String, Object> c = (Map<String, Object>) envelope.get("case");
                Map<String, Object> result = run(c);
                result.put("name", envelope.get("name"));
                System.out.println("@RESULT " + JSON.writeValueAsString(result));
            }
        }
    }
}
