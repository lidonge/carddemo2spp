domain carddemo;

scope {
    local {
        at resource(carddemoDb) persist userSecurityRow insert keys (userId) insertUserSecurityRow;
        repository userSecurityRow where (userId == userSecurityRow.userId) using journalRecords for update optional lockUserSecurityRow;
        at resource(carddemoDb) persist userSecurityRow upsert keys (userId) writeUserSecurityRow;
        at resource(carddemoDb) persist userSecurityRow delete keys (userId) deleteUserSecurityRow;
        repository userSecurityRowArray where (userId == userSecurityRow.userId) using journalRecords findSignOnUser;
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
