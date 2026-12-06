package free.carddemo.oracle;

import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** Reflection bridge between cb2j generated record classes and JSON-like maps. */
public final class Reflect {
    private Reflect() {}

    private static List<Field> fields(Class<?> type) {
        List<Field> out = new ArrayList<>();
        for (Class<?> c = type; c != null && c != Object.class; c = c.getSuperclass()) {
            for (Field f : c.getDeclaredFields()) {
                if (!Modifier.isStatic(f.getModifiers())) out.add(f);
            }
        }
        return out;
    }

    private static boolean isGroup(Field f) {
        Class<?> t = f.getType();
        return !t.isPrimitive() && !t.getName().startsWith("java.") && !t.isEnum() && !t.isArray()
                && t.getName().startsWith("free.carddemo.");
    }

    /** Set every key found at any nesting depth; returns the keys that matched nothing. */
    public static List<String> fill(Object target, Map<String, Object> values) {
        List<String> missing = new ArrayList<>();
        for (Map.Entry<String, Object> e : values.entrySet()) {
            if (!set(target, e.getKey(), e.getValue())) missing.add(e.getKey());
        }
        return missing;
    }

    private static boolean set(Object target, String name, Object value) {
        boolean found = false;
        try {
            for (Field f : fields(target.getClass())) {
                f.setAccessible(true);
                if (f.getName().equals(name) && !Modifier.isFinal(f.getModifiers())) {
                    f.set(target, convert(f, f.get(target), value));
                    found = true;
                }
            }
            for (Field f : fields(target.getClass())) {
                if (isGroup(f)) {
                    f.setAccessible(true);
                    Object child = f.get(target);
                    if (child != null && set(child, name, value)) found = true;
                }
            }
            return found;
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(e);
        }
    }

    @SuppressWarnings("unchecked")
    private static Object convert(Field f, Object current, Object v) {
        Class<?> t = f.getType();
        if (t == String.class) {
            String s = v == null ? "" : String.valueOf(v);
            int width = current instanceof String c ? c.length() : s.length();
            if (s.length() > width) return s.substring(0, width);
            return s + " ".repeat(width - s.length());
        }
        if (t == Integer.class) return Integer.valueOf(String.valueOf(v));
        if (t == Long.class) return Long.valueOf(String.valueOf(v));
        if (t == BigDecimal.class) {
            int scale = current instanceof BigDecimal b ? b.scale() : 2;
            return new BigDecimal(String.valueOf(v)).setScale(scale, java.math.RoundingMode.DOWN);
        }
        if (t == String[].class) {
            String[] arr = ((String[]) current).clone();
            List<Object> list = (List<Object>) v;
            for (int i = 0; i < arr.length && i < list.size(); i++) {
                int w = arr[i].length();
                String s = String.valueOf(list.get(i));
                arr[i] = s.length() > w ? s.substring(0, w) : s + " ".repeat(w - s.length());
            }
            return arr;
        }
        throw new IllegalArgumentException("Unsupported field type " + t + " for " + f.getName());
    }

    /** Flatten a record to an ordered name/value map. Nested groups win over alias copies; FILLER is skipped. */
    public static Map<String, Object> dump(Object source) {
        Map<String, Object> out = new LinkedHashMap<>();
        try {
            for (Field f : fields(source.getClass())) {
                if (!Modifier.isPublic(f.getModifiers()) || !isGroup(f)) continue;
                Object v = f.get(source);
                if (v != null) out.putAll(dump(v));
            }
            for (Field f : fields(source.getClass())) {
                if (!Modifier.isPublic(f.getModifiers())) continue;
                Object v = f.get(source);
                if (v == null) continue;
                if (v instanceof String || v instanceof Integer || v instanceof Long) out.putIfAbsent(f.getName(), v);
                else if (v instanceof BigDecimal b) out.putIfAbsent(f.getName(), b.toPlainString());
                else if (v instanceof String[] a) out.putIfAbsent(f.getName(), List.of(a));
            }
        } catch (IllegalAccessException e) {
            throw new IllegalStateException(e);
        }
        return out;
    }
}
