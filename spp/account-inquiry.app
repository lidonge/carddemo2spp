domain carddemo;

scope {
    local {
        repository(argument(0, CardAccountUpdateRow.id), CardAccountUpdateRow[]) using journalRecords findInquiryAccount;
    }
}
