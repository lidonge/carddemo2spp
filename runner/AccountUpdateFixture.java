package demo.carddemo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import javax.sql.DataSource;

/** Seeds and reads the generated account master tables during differential tests. */
final class AccountUpdateFixture {
    private record Column(String fact, String column) {
        static Column parse(String mapping) {
            String[] pair = mapping.split(":", 2);
            return new Column(pair[0], pair[pair.length - 1]);
        }
    }

    private record Table(String name, String output, List<Column> columns) {
        Table(String name, String output, String columns) {
            this(name, output, Arrays.stream(columns.split(" ")).map(Column::parse).toList());
        }

        String projection() {
            return String.join(", ", columns.stream().map(Column::column).toList());
        }
    }

    private static final List<Table> MASTERS = List.of(
            new Table("CARD_ACCOUNT_MASTER", "accounts",
                    "id active balance creditLimit cashLimit opened expires reissued credit debit zip accountGroup"),
            new Table("CARD_CUSTOMER_MASTER", "customers",
                    "customer first middle last address1 address2 address3 state country zip phone1 phone2 ssn "
                            + "governmentId birthDate eftAccount primaryHolder fico"));

    private AccountUpdateFixture() {}

    static void seed(DataSource source, JsonNode fixture) throws SQLException {
        try (var connection = source.getConnection(); var reset = connection.createStatement()) {
            for (Table table : MASTERS) {
                reset.executeUpdate("ALTER TABLE " + table.name() + " DROP CONSTRAINT IF EXISTS FIXTURE_REWRITE_FAILURE");
            }
            connection.setAutoCommit(false);
            reset.executeUpdate("DELETE FROM spp_object_snapshot WHERE object_type IN ('CardAccountUpdateRow', 'CardCustomerUpdateRow')");
            for (Table table : MASTERS) {
                reset.executeUpdate("DELETE FROM " + table.name());
                String bind = String.join(", ", Collections.nCopies(table.columns().size(), "?"));
                String sql = "INSERT INTO " + table.name() + " (" + table.projection() + ") VALUES (" + bind + ")";
                try (var insert = connection.prepareStatement(sql)) {
                    for (JsonNode row : fixture.required(table.output())) {
                        for (int index = 0; index < table.columns().size(); index++) {
                            var value = row.required(table.columns().get(index).fact());
                            if (value.isIntegralNumber()) {
                                insert.setLong(index + 1, value.longValue());
                            } else {
                                insert.setString(index + 1, value.textValue());
                            }
                        }
                        insert.addBatch();
                    }
                    insert.executeBatch();
                }
            }
            connection.commit();
            switch (fixture.required("failWrite").asText()) {
                case "A" -> reset.executeUpdate("ALTER TABLE CARD_ACCOUNT_MASTER ADD CONSTRAINT FIXTURE_REWRITE_FAILURE "
                        + "CHECK (id <> '00000000001') NOCHECK");
                case "C" -> reset.executeUpdate("ALTER TABLE CARD_CUSTOMER_MASTER ADD CONSTRAINT FIXTURE_REWRITE_FAILURE "
                        + "CHECK (customer <> 7) NOCHECK");
                default -> { }
            }
        }
    }

    static ObjectNode read(DataSource source, ObjectMapper mapper) throws SQLException {
        ObjectNode snapshot = mapper.createObjectNode();
        try (var connection = source.getConnection(); var select = connection.createStatement()) {
            for (Table table : MASTERS) {
                ArrayNode output = snapshot.putArray(table.output());
                String sql = "SELECT " + table.projection() + " FROM " + table.name()
                        + " ORDER BY " + table.columns().getFirst().column();
                try (var rows = select.executeQuery(sql)) {
                    while (rows.next()) {
                        var row = output.addObject();
                        for (Column column : table.columns()) {
                            row.set(column.fact(), mapper.valueToTree(rows.getObject(column.column())));
                        }
                    }
                }
            }
        }
        return snapshot;
    }
}
