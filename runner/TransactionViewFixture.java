package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

/** Seeds and observes the generated transaction table for the differential harness. */
final class TransactionViewFixture {
    private static final List<String> COLUMNS = List.of(
            "id", "card", "type", "category", "source", "description", "amount",
            "original", "processed", "merchant", "name", "city", "zip");
    private static final String TABLE = "CARD_JOURNAL_ROWS";
    private static final String PROJECTION = String.join(", ", COLUMNS);

    private TransactionViewFixture() {}

    static void seed(DataSource dataSource, JsonNode rows) throws SQLException {
        String parameters = String.join(", ", java.util.Collections.nCopies(COLUMNS.size(), "?"));
        try (var connection = dataSource.getConnection();
             var reset = connection.createStatement();
             var insert = connection.prepareStatement("INSERT INTO " + TABLE + " (" + PROJECTION + ") VALUES (" + parameters + ")")) {
            connection.setAutoCommit(false);
            reset.executeUpdate("DELETE FROM " + TABLE);
            for (JsonNode row : rows) {
                for (int index = 0; index < COLUMNS.size(); index++) {
                    var field = row.required(COLUMNS.get(index));
                    if (field.isIntegralNumber()) {
                        insert.setLong(index + 1, field.longValue());
                    } else {
                        insert.setString(index + 1, field.textValue());
                    }
                }
                insert.addBatch();
            }
            insert.executeBatch();
            connection.commit();
        }
    }

    static ArrayNode read(DataSource dataSource, ObjectMapper mapper) throws SQLException {
        var snapshot = mapper.createArrayNode();
        try (var connection = dataSource.getConnection();
             var select = connection.createStatement();
             var rows = select.executeQuery("SELECT " + PROJECTION + " FROM " + TABLE + " ORDER BY id")) {
            while (rows.next()) {
                var row = snapshot.addObject();
                for (String column : COLUMNS) {
                    if (column.equals("amount") || column.equals("merchant")) {
                        row.put(column, rows.getLong(column));
                    } else {
                        row.put(column, rows.getString(column));
                    }
                }
            }
        }
        return snapshot;
    }
}
