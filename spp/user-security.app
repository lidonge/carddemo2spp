domain carddemo;

scope {
    local {
        at resource(carddemoDb) persist(insert, argument(0, UserSecurityRow.userId)) insertUserSecurityRow;
        repository(argument(0, UserSecurityRow.userId), UserSecurityRow) using journalRecords for update optional lockUserSecurityRow;
        at resource(carddemoDb) persist(upsert, argument(0, UserSecurityRow.userId)) writeUserSecurityRow;
        at resource(carddemoDb) persist(delete, argument(0, UserSecurityRow.userId)) deleteUserSecurityRow;
        repository(argument(0, UserSecurityRow.userId), UserSecurityRow[]) using journalRecords findSignOnUser;
    }
}

map USER_SECURITY {
    userId = String(8) userId;
    firstName = String(20) firstName;
    lastName = String(20) lastName;
    password = String(8) password;
    userType = String(1) userType;
    filler = String(23) filler;
}
