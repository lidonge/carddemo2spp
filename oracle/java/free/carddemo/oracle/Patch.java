package free.carddemo.oracle;

import java.math.BigDecimal;
import java.math.RoundingMode;

/** Helpers referenced by the scratch source patches that bridge cb2j code generation gaps. */
public final class Patch {
    private Patch() {}

    /** COMPUTE into PIC +9(n).99: sign, n integer digits, point, scale digits (truncated). */
    public static String editSigned(BigDecimal value, int digits, int scale) {
        BigDecimal v = value.setScale(scale, RoundingMode.DOWN);
        String body = v.abs().toPlainString();
        int point = body.indexOf('.');
        String whole = point < 0 ? body : body.substring(0, point);
        String frac = point < 0 ? "" : body.substring(point + 1);
        if (whole.length() > digits) whole = whole.substring(whole.length() - digits);
        return (v.signum() < 0 ? "-" : "+") + "0".repeat(digits - whole.length()) + whole + "." + frac;
    }

    /** MOVE to PIC -z(n-1)9.99: fixed sign position (minus or blank), zero-suppressed integer part, point, decimals. */
    public static String editMinusZ(BigDecimal value, int digits, int scale) {
        BigDecimal v = value.setScale(scale, RoundingMode.DOWN);
        String body = v.abs().toPlainString();
        int point = body.indexOf('.');
        String whole = point < 0 ? body : body.substring(0, point);
        String frac = point < 0 ? "" : body.substring(point + 1);
        if (whole.length() > digits) whole = whole.substring(whole.length() - digits);
        return (v.signum() < 0 ? "-" : " ") + " ".repeat(digits - whole.length()) + whole + "." + frac;
    }

    /** MOVE of a PIC S9(11) COMP-3 item to PIC X(6): the six packed bytes (11 digits and a C sign), one char per byte. */
    public static String packedAccount(Object value) {
        String digits = String.format("%011d", new java.math.BigInteger(String.valueOf(value).trim()).abs()) + "C";
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < 12; i += 2) out.append((char) Integer.parseInt(digits.substring(i, i + 2), 16));
        return out.toString();
    }

    /** STRING ... INTO receiver without POINTER: only the characters sent are stored, the rest of the item keeps its content. */
    public static String stringInto(String old, String sent, int width) {
        String padded = old == null ? "" : old;
        if (padded.length() < width) padded = padded + " ".repeat(width - padded.length());
        if (sent.length() >= width) return sent.substring(0, width);
        return sent + padded.substring(sent.length(), width);
    }

    /** The same for a field of the map storage. */
    public static void stringIntoCells(free.cobol2java.java.CellValue cells, int offset, int length, String sent) {
        String text = sent.length() > length ? sent.substring(0, length) : sent;
        if (!text.isEmpty()) cells.characters(offset, text.length(), text, false);
    }
}
