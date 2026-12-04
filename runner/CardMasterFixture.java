package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.sql.SQLException;
import javax.sql.DataSource;

/** Seeds and snapshots the card master table for migration difftests. */
final class CardMasterFixture {
    private CardMasterFixture() {}

    static void seed(DataSource dataSource, JsonNode rows) throws SQLException {
        try (var connection = dataSource.getConnection();
             var reset = connection.createStatement();
             var insert = connection.prepareStatement(
                     "INSERT INTO CARD_MASTER (card, account, name, expires, active) VALUES (?, ?, ?, ?, ?)")) {
            connection.setAutoCommit(false);
            reset.executeUpdate("DELETE FROM CARD_MASTER");
            for (JsonNode row : rows) {
                insert.setString(1, row.required("card").asText());
                insert.setLong(2, row.required("account").asLong());
                insert.setString(3, row.required("name").asText());
                insert.setString(4, row.required("expires").asText());
                insert.setString(5, row.required("active").asText());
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
             var rows = select.executeQuery("SELECT card, account, name, expires, active FROM CARD_MASTER ORDER BY card")) {
            while (rows.next()) {
                snapshot.addObject()
                        .put("card", rows.getString("card"))
                        .put("account", rows.getLong("account"))
                        .put("name", rows.getString("name"))
                        .put("expires", rows.getString("expires"))
                        .put("active", rows.getString("active"));
            }
        }
        return snapshot;
    }
}
