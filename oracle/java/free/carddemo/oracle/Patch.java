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
}
