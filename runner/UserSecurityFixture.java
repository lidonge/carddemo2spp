package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

/** Seeds and reads the public demo's synthetic security records. */
final class UserSecurityFixture {
    private static final List<String> FIELDS =
            List.of("userId", "firstName", "lastName", "password", "userType", "filler");

    private UserSecurityFixture() {}

    static void seed(DataSource source, JsonNode fixtures) throws SQLException {
        JsonNode users = fixtures.isArray() ? fixtures : fixtures.required("rows");
        try (var connection = source.getConnection();
             var reset = connection.createStatement();
             var insert = connection.prepareStatement(
                     "INSERT INTO USER_SECURITY (" + String.join(", ", FIELDS) + ") VALUES (?, ?, ?, ?, ?, ?)")) {
            connection.setAutoCommit(false);
            reset.executeUpdate("ALTER TABLE USER_SECURITY DROP CONSTRAINT IF EXISTS FIXTURE_USER_ADD_FAILURE");
            reset.executeUpdate("ALTER TABLE USER_SECURITY DROP CONSTRAINT IF EXISTS FIXTURE_USER_UPDATE_FAILURE");
            reset.executeUpdate("DELETE FROM spp_object_snapshot WHERE object_type = 'UserSecurityRow'");

            reset.executeUpdate("DROP TABLE IF EXISTS FIXTURE_USER_DELETE_GUARD");
            reset.executeUpdate("DELETE FROM USER_SECURITY");
            for (JsonNode row : users) {
                for (int i = 0; i < FIELDS.size(); i++) {
                    insert.setString(i + 1, row.required(FIELDS.get(i)).asText());
                }
                insert.addBatch();
            }
            insert.executeBatch();
            connection.commit();
            if (fixtures.path("failDelete").asBoolean()) {
                reset.executeUpdate("CREATE TABLE FIXTURE_USER_DELETE_GUARD ("
                        + "userId VARCHAR(8) REFERENCES USER_SECURITY(userId))");
                reset.executeUpdate("INSERT INTO FIXTURE_USER_DELETE_GUARD VALUES ('BlockMe ')");
                connection.commit();
            }
            if (fixtures.path("failUpdate").asBoolean()) {
                reset.executeUpdate("ALTER TABLE USER_SECURITY ADD CONSTRAINT FIXTURE_USER_UPDATE_FAILURE "
                        + "CHECK (firstName <> 'Disallowed fixture  ')");
            }
            if (fixtures.path("failWrite").asBoolean()) {
                reset.executeUpdate("ALTER TABLE USER_SECURITY ADD CONSTRAINT FIXTURE_USER_ADD_FAILURE "
                        + "CHECK (userId <> 'REJECT  ')");
            }
        }
    }

    static ArrayNode read(DataSource source, ObjectMapper mapper) throws SQLException {
        ArrayNode snapshot = mapper.createArrayNode();
        try (var connection = source.getConnection();
             var query = connection.createStatement();
             var rows = query.executeQuery("SELECT " + String.join(", ", FIELDS) + " FROM USER_SECURITY ORDER BY userId")) {
            while (rows.next()) {
                var row = snapshot.addObject();
                for (String field : FIELDS) {
                    row.put(field, rows.getString(field));
                }
            }
        }
        return snapshot;
    }
}
