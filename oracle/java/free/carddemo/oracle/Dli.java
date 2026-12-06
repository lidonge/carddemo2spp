package free.carddemo.oracle;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import free.cobol2java.java.CobolReference;
import free.cobol2java.java.CobolString;
import free.cobol2java.java.CobolUtf8Codec;
import free.cobol2java.java.GroupAccessCodec;
import java.lang.reflect.Field;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * IMS DL/I (CBLTDLI) runtime for the PAUTSUM0 root / PAUTDTL1 child hierarchy, held in an H2
 * in-memory database. Used only by the CardDemo authorization oracle.
 *
 * Status codes follow IMS: blank ok, GE not found, GB end of database, II duplicate insert,
 * DJ no prior hold call, TC PSB already scheduled. Child twins are ordered by (PA-AUTH-DATE-9C,
 * PA-AUTH-TIME-9C) ascending, the packed-decimal byte order of the PAUT9CTS sequence field.
 */
public final class Dli {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static Connection db;
    private static boolean scheduled;
    private static long rootPos;     // id of the current root, 0 none
    private static long childPos;    // id of the current child, 0 none
    private static long holdId;      // id eligible for REPL/DLET, 0 none
    private static final Map<String, String> FORCED = new HashMap<>();
    public static final List<String> CALLS = new ArrayList<>();

    private Dli() {}

    public static synchronized void reset(Map<String, String> forcedStatus) throws SQLException {
        if (db != null) db.close();
        db = DriverManager.getConnection("jdbc:h2:mem:dli" + System.nanoTime() + ";DB_CLOSE_DELAY=-1");
        try (var s = db.createStatement()) {
            s.execute("CREATE TABLE SEG (ID BIGINT AUTO_INCREMENT PRIMARY KEY, KIND VARCHAR(8) NOT NULL, "
                    + "ACCT VARCHAR(16) NOT NULL, K1 BIGINT NOT NULL, K2 BIGINT NOT NULL, DATA VARCHAR(4000) NOT NULL)");
            s.execute("CREATE UNIQUE INDEX SEG_KEY ON SEG (KIND, ACCT, K1, K2)");
        }
        scheduled = false;
        rootPos = childPos = holdId = 0;
        FORCED.clear();
        if (forcedStatus != null) FORCED.putAll(forcedStatus);
        CALLS.clear();
    }

    public static boolean scheduled() { return scheduled; }

    /** CICS SYNCPOINT: DBCTL releases the PSB at the sync point and drops positioning. */
    public static void syncpoint() {
        scheduled = false;
        rootPos = childPos = holdId = 0;
    }

    private static String str(Object v) { return v == null ? "" : String.valueOf(v); }

    private static Object field(Object o, String suffix) throws IllegalAccessException {
        for (Field f : o.getClass().getDeclaredFields()) {
            if (f.getName().endsWith(suffix)) { f.setAccessible(true); return f.get(o); }
        }
        return null;
    }

    private record Ssa(String segment, String value) {}

    private static Ssa ssa(Object o) throws IllegalAccessException {
        return new Ssa(str(field(o, "Seg")).trim(), field(o, "Val") == null ? null : str(field(o, "Val")).trim());
    }

    /** Key image the program builds for an account id: digits left-aligned, cut to the 6-byte SSA value. */
    static String accountImage(String acct) {
        String digits = acct.replaceFirst("^0+(?=.)", "");
        return digits.length() > 6 ? digits.substring(0, 6) : digits;
    }

    private static void status(Object pcb, String code, String seg) throws Exception {
        String two = (code + "  ").substring(0, 2);
        Object inner = pcb.getClass().getField("pautbpcb").get(pcb);
        inner.getClass().getField("pautPcbStatus").set(inner, two);
        inner.getClass().getField("pautSegName").set(inner, (seg + "        ").substring(0, 8));
        pcb.getClass().getField("pautPcbStatus").set(pcb, two);
    }

    @SuppressWarnings("unchecked")
    public static synchronized Object execute(Object... args) throws Exception {
        String func = str(args[0] instanceof CobolReference<?> r ? r.get() : args[0]).trim();
        CALLS.add(func);
        if (func.equals("SCHD") || func.equals("TERM")) {
            CobolReference<String> dibstat = (CobolReference<String>) args[2];
            String forced = FORCED.get(func);
            String code = forced != null ? forced : "  ";
            if (forced == null && func.equals("SCHD")) {
                if (scheduled) code = "TC"; else scheduled = true;
            }
            if (func.equals("TERM") && forced == null) syncpoint();
            dibstat.set(code);
            return null;
        }
        Object pcb = args[1];
        Object io = args[2];
        List<Ssa> ssas = new ArrayList<>();
        for (int i = 3; i < args.length; i++) ssas.add(ssa(args[i]));
        String forced = FORCED.get(func);
        if (!ssas.isEmpty() && FORCED.containsKey(func + ":" + ssas.get(ssas.size() - 1).segment())) {
            forced = FORCED.get(func + ":" + ssas.get(ssas.size() - 1).segment());
        }
        if (forced != null) { status(pcb, forced, ""); return null; }
        switch (func) {
            case "GU" -> get(pcb, io, ssas, false);
            case "GN" -> get(pcb, io, ssas, true);
            case "GNP" -> getNextInParent(pcb, io, ssas);
            case "ISRT" -> insert(pcb, io, ssas);
            case "REPL" -> replace(pcb, io);
            case "DLET" -> delete(pcb);
            default -> status(pcb, "AD", "");
        }
        return null;
    }

    private static Map<String, Object> read(String data) throws Exception {
        return JSON.readValue(data, new TypeReference<LinkedHashMap<String, Object>>() {});
    }

    private static void load(Object io, String data) throws Exception {
        Reflect.fill(io, read(data));
    }

    private static long[] keyOf(Object io, String kind) {
        Map<String, Object> m = Reflect.dump(io);
        if (kind.equals("PAUTSUM0")) return new long[] {Long.parseLong(str(m.get("paAcctId"))), 0};
        return new long[] {Long.parseLong(str(m.get("paAuthDate9c"))), Long.parseLong(str(m.get("paAuthTime9c")))};
    }

    private static void get(Object pcb, Object io, List<Ssa> ssas, boolean next) throws Exception {
        Ssa root = ssas.get(0);
        if (!root.segment().equals("PAUTSUM0")) { status(pcb, "AK", root.segment()); return; }
        String sql = "SELECT ID, ACCT, DATA FROM SEG WHERE KIND = 'PAUTSUM0' ";
        if (next && rootPos != 0) {
            sql += "AND CAST(ACCT AS BIGINT) > (SELECT CAST(ACCT AS BIGINT) FROM SEG WHERE ID = " + rootPos + ") ";
        }
        sql += "ORDER BY CAST(ACCT AS BIGINT)";
        try (PreparedStatement p = db.prepareStatement(sql); ResultSet rs = p.executeQuery()) {
            while (rs.next()) {
                if (root.value() != null && !accountImage(rs.getString(2)).equals(root.value())) continue;
                load(io, rs.getString(3));
                rootPos = holdId = rs.getLong(1);
                childPos = 0;
                status(pcb, "  ", "PAUTSUM0");
                return;
            }
        }
        status(pcb, next ? "GB" : "GE", "");
    }

    private static void getNextInParent(Object pcb, Object io, List<Ssa> ssas) throws Exception {
        Ssa seg = ssas.get(0);
        if (rootPos == 0) { status(pcb, "GP", ""); return; }
        String acct;
        try (var q = db.prepareStatement("SELECT ACCT FROM SEG WHERE ID = ?")) {
            q.setLong(1, rootPos);
            ResultSet rs = q.executeQuery(); rs.next(); acct = rs.getString(1);
        }
        long afterK1 = -1, afterK2 = -1;
        if (childPos != 0) {
            try (var q = db.prepareStatement("SELECT K1, K2 FROM SEG WHERE ID = ?")) {
                q.setLong(1, childPos);
                ResultSet rs = q.executeQuery(); rs.next(); afterK1 = rs.getLong(1); afterK2 = rs.getLong(2);
            }
        }
        try (PreparedStatement p = db.prepareStatement(
                "SELECT ID, DATA, K1, K2 FROM SEG WHERE KIND = 'PAUTDTL1' AND ACCT = ? ORDER BY K1, K2")) {
            p.setString(1, acct);
            ResultSet rs = p.executeQuery();
            while (rs.next()) {
                long k1 = rs.getLong(3), k2 = rs.getLong(4);
                if (childPos != 0 && (k1 < afterK1 || (k1 == afterK1 && k2 <= afterK2))) continue;
                if (seg.value() != null && !keyImage(k1, k2).equals(seg.value())) continue;
                load(io, rs.getString(2));
                childPos = holdId = rs.getLong(1);
                status(pcb, "  ", "PAUTDTL1");
                return;
            }
        }
        status(pcb, "GE", "");
    }

    /** SSA value image of the child key, computed with the same group codec the generated MOVE uses. */
    static String keyImage(long k1, long k2) {
        free.carddemo.models.PaAuthorizationKey key = new free.carddemo.models.PaAuthorizationKey();
        key.paAuthDate9c = (int) k1;
        key.paAuthTime9c = (int) k2;
        return CobolString.fixed(CobolUtf8Codec.sliceState(CobolUtf8Codec.decodeState(GroupAccessCodec.encode(key,
                GroupAccessCodec.owned("PaAuthorizationKey", GroupAccessCodec.layout(8,
                        GroupAccessCodec.packed("paAuthDate9c", 0, 3, 0, 5, 0, GroupAccessCodec.NumberType.INTEGER, true),
                        GroupAccessCodec.packed("paAuthTime9c", 3, 5, 0, 9, 0, GroupAccessCodec.NumberType.INTEGER, true))))),
                0, 8), 8);
    }

    private static void insert(Object pcb, Object io, List<Ssa> ssas) throws Exception {
        Ssa last = ssas.get(ssas.size() - 1);
        String data = JSON.writeValueAsString(Reflect.dump(io));
        if (last.segment().equals("PAUTSUM0")) {
            long[] k = keyOf(io, "PAUTSUM0");
            String acct = String.valueOf(k[0]);
            if (exists("PAUTSUM0", acct, k[0], 0)) { status(pcb, "II", "PAUTSUM0"); return; }
            rootPos = holdId = put("PAUTSUM0", acct, k[0], 0, data);
            childPos = 0;
            status(pcb, "  ", "PAUTSUM0");
            return;
        }
        Ssa parent = ssas.get(0);
        long parentId = 0;
        String acct = null;
        try (var p = db.prepareStatement("SELECT ID, ACCT FROM SEG WHERE KIND = 'PAUTSUM0' ORDER BY CAST(ACCT AS BIGINT)")) {
            ResultSet rs = p.executeQuery();
            while (rs.next()) {
                boolean hit = parent.value() == null ? rs.getLong(1) == rootPos
                        : accountImage(rs.getString(2)).equals(parent.value());
                if (hit) { parentId = rs.getLong(1); acct = rs.getString(2); break; }
            }
        }
        if (parentId == 0) { status(pcb, "GE", ""); return; }
        long[] k = keyOf(io, "PAUTDTL1");
        if (exists("PAUTDTL1", acct, k[0], k[1])) { status(pcb, "II", "PAUTDTL1"); return; }
        childPos = holdId = put("PAUTDTL1", acct, k[0], k[1], data);
        rootPos = parentId;
        status(pcb, "  ", "PAUTDTL1");
    }

    private static boolean exists(String kind, String acct, long k1, long k2) throws SQLException {
        try (var p = db.prepareStatement("SELECT 1 FROM SEG WHERE KIND = ? AND ACCT = ? AND K1 = ? AND K2 = ?")) {
            p.setString(1, kind); p.setString(2, acct); p.setLong(3, k1); p.setLong(4, k2);
            return p.executeQuery().next();
        }
    }

    private static long put(String kind, String acct, long k1, long k2, String data) throws SQLException {
        try (var p = db.prepareStatement("INSERT INTO SEG (KIND, ACCT, K1, K2, DATA) VALUES (?,?,?,?,?)",
                java.sql.Statement.RETURN_GENERATED_KEYS)) {
            p.setString(1, kind); p.setString(2, acct); p.setLong(3, k1); p.setLong(4, k2); p.setString(5, data);
            p.executeUpdate();
            ResultSet rs = p.getGeneratedKeys(); rs.next(); return rs.getLong(1);
        }
    }

    private static void replace(Object pcb, Object io) throws Exception {
        if (holdId == 0) { status(pcb, "DJ", ""); return; }
        try (var p = db.prepareStatement("UPDATE SEG SET DATA = ? WHERE ID = ?")) {
            p.setString(1, JSON.writeValueAsString(Reflect.dump(io))); p.setLong(2, holdId);
            p.executeUpdate();
        }
        status(pcb, "  ", "");
    }

    private static void delete(Object pcb) throws Exception {
        if (holdId == 0) { status(pcb, "DJ", ""); return; }
        try (var p = db.prepareStatement("DELETE FROM SEG WHERE ID = ? OR (KIND = 'PAUTDTL1' AND ACCT = "
                + "(SELECT ACCT FROM SEG WHERE ID = ? AND KIND = 'PAUTSUM0'))")) {
            p.setLong(1, holdId); p.setLong(2, holdId);
            p.executeUpdate();
        }
        holdId = 0;
        status(pcb, "  ", "");
    }

    /** Seed a segment from a fixture; child fixtures carry the owning account in _acct. */
    public static synchronized void seed(String kind, Map<String, Object> segment, Object blankRecord) throws Exception {
        Map<String, Object> copy = new LinkedHashMap<>(segment);
        Object owner = copy.remove("_acct");
        Reflect.fill(blankRecord, copy);
        long[] k = keyOf(blankRecord, kind);
        String acct = kind.equals("PAUTSUM0") ? String.valueOf(k[0]) : str(owner).replaceFirst("^0+(?=.)", "");
        put(kind, acct, k[0], k[1], JSON.writeValueAsString(Reflect.dump(blankRecord)));
    }

    public static synchronized List<Map<String, Object>> dumpAll() throws Exception {
        List<Map<String, Object>> out = new ArrayList<>();
        try (var p = db.prepareStatement("SELECT KIND, ACCT, DATA FROM SEG ORDER BY CASE KIND WHEN 'PAUTSUM0' THEN 0 ELSE 1 END, "
                + "CAST(ACCT AS BIGINT), K1, K2")) {
            ResultSet rs = p.executeQuery();
            while (rs.next()) {
                Map<String, Object> row = new LinkedHashMap<>();
                row.put("segment", rs.getString(1));
                row.put("account", rs.getString(2));
                row.put("fields", read(rs.getString(3)));
                out.add(row);
            }
        }
        return out;
    }
}
