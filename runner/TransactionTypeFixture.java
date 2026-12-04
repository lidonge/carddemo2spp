package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.sql.SQLException;
import javax.sql.DataSource;

/** Loads synthetic rows into the generated APP tables and observes after-images. */
final class TransactionTypeFixture {
    private TransactionTypeFixture() {}

    static void seed(DataSource source, JsonNode fixture) throws SQLException {
        try (var connection = source.getConnection();
             var reset = connection.createStatement();
             var types = connection.prepareStatement("INSERT INTO TRANSACTION_TYPE (code, description) VALUES (?, ?)");
             var categories = connection.prepareStatement(
                     "INSERT INTO TRANSACTION_TYPE_CATEGORY (typeCode, categoryCode, description) VALUES (?, ?, ?)")) {
            connection.setAutoCommit(false);
            reset.executeUpdate("DELETE FROM TRANSACTION_TYPE_CATEGORY");
            reset.executeUpdate("DELETE FROM TRANSACTION_TYPE");
            reset.executeUpdate("DELETE FROM spp_object_snapshot WHERE object_type IN ('TransactionTypeRow','TransactionTypeCategory')");
            for (JsonNode row : fixture.required("types")) {
                types.setString(1, row.required("code").asText());
                types.setString(2, row.required("description").asText());
                types.addBatch();
            }
            types.executeBatch();
            for (JsonNode row : fixture.required("categories")) {
                categories.setString(1, row.required("code").asText());
                categories.setString(2, row.required("category").asText());
                categories.setString(3, row.required("description").asText());
                categories.addBatch();
            }
            categories.executeBatch();
            connection.commit();
        }
    }

    static ObjectNode read(DataSource source, ObjectMapper mapper) throws SQLException {
        ObjectNode snapshot = mapper.createObjectNode();
        var types = snapshot.putArray("types");
        var categories = snapshot.putArray("categories");
        try (var connection = source.getConnection(); var query = connection.createStatement()) {
            try (var rows = query.executeQuery("SELECT code, description FROM TRANSACTION_TYPE ORDER BY code")) {
                while (rows.next()) {
                    types.addObject().put("code", rows.getString(1)).put("description", rows.getString(2));
                }
            }
            try (var rows = query.executeQuery(
                    "SELECT typeCode, categoryCode, description FROM TRANSACTION_TYPE_CATEGORY ORDER BY typeCode, categoryCode")) {
                while (rows.next()) {
                    categories.addObject().put("code", rows.getString(1)).put("category", rows.getString(2))
                            .put("description", rows.getString(3));
                }
            }
        }
        return snapshot;
    }
}
