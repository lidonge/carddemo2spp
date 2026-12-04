domain carddemo;

scope {
    local {
        repository row where (code == row.code) using journalRecords optional findMaintainedType;
        at resource(carddemoDb) persist row insert keys (code) addMaintainedType;
    }
}
