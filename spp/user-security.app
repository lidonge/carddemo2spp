domain carddemo;

scope {
    local {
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
