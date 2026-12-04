package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.sql.SQLException;
import java.util.Collections;
import java.util.List;
import java.util.Set;
import javax.sql.DataSource;

/** Test-only fixtures and after-images for the APP-generated AUTHFRDS table. */
final class AuthorizationFraudFixture {
    private static final List<String> COLUMNS = List.of(
            "cardNumber", "authorizationKey", "authorizationType", "expiry", "messageType", "messageSource",
            "authorizationId", "responseCode", "responseReason", "processingCode", "amountCents", "approvedCents",
            "categoryCode", "countryCode", "posMode", "merchantId", "merchantName", "merchantCity", "merchantState",
            "merchantZip", "transactionId", "matchStatus", "fraudAction", "reportDate", "accountId", "customerId");
    private static final Set<String> NUMERIC = Set.of(
            "authorizationKey", "amountCents", "approvedCents", "posMode", "reportDate", "accountId", "customerId");
    private static final String COLUMN_LIST = String.join(", ", COLUMNS);

    private AuthorizationFraudFixture() {}

    static void seed(DataSource source, JsonNode fixture) throws SQLException {
        var parameters = String.join(",", Collections.nCopies(COLUMNS.size(), "?"));
        try (var connection = source.getConnection();
             var reset = connection.createStatement();
             var insert = connection.prepareStatement(
                     "INSERT INTO AUTHFRDS (" + COLUMN_LIST + ") VALUES (" + parameters + ")")) {
            reset.executeUpdate("ALTER TABLE AUTHFRDS DROP CONSTRAINT IF EXISTS FIXTURE_FRAUD_TYPE");
            reset.executeUpdate("ALTER TABLE AUTHFRDS DROP CONSTRAINT IF EXISTS FIXTURE_FRAUD_ACTION");
            connection.setAutoCommit(false);
            reset.executeUpdate("DELETE FROM AUTHFRDS");
            reset.executeUpdate("DELETE FROM spp_object_snapshot WHERE object_type = 'AuthorizationFraudRow'");
            for (JsonNode row : fixture.required("rows")) {
                for (int index = 0; index < COLUMNS.size(); index++) {
                    String name = COLUMNS.get(index);
                    if (NUMERIC.contains(name)) {
                        insert.setLong(index + 1, row.required(name).asLong());
                    } else {
                        insert.setString(index + 1, row.required(name).asText());
                    }
                }
                insert.addBatch();
            }
            insert.executeBatch();
            connection.commit();
            if (fixture.path("rejectType").asBoolean()) {
                reset.executeUpdate("ALTER TABLE AUTHFRDS ADD CONSTRAINT FIXTURE_FRAUD_TYPE CHECK (authorizationType <> 'FAIL')");
            }
            if (fixture.path("rejectUpdate").asBoolean()) {
                reset.executeUpdate("ALTER TABLE AUTHFRDS ADD CONSTRAINT FIXTURE_FRAUD_ACTION CHECK (fraudAction <> 'X')");
            }
        }
    }

    static ArrayNode read(DataSource source, ObjectMapper mapper) throws SQLException {
        ArrayNode snapshot = mapper.createArrayNode();
        try (var connection = source.getConnection(); var query = connection.createStatement();
             var rows = query.executeQuery("SELECT " + COLUMN_LIST + " FROM AUTHFRDS ORDER BY cardNumber, authorizationKey")) {
            while (rows.next()) {
                var row = snapshot.addObject();
                for (String field : COLUMNS) {
                    if (NUMERIC.contains(field)) {
                        row.put(field, rows.getLong(field));
                    } else {
                        row.put(field, rows.getString(field));
                    }
                }
            }
        }
        return snapshot;
    }
}
