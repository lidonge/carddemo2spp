domain carddemo;

tables entities {
    table TRANSACTION_TYPE(TransactionTypeRow) {
        primarykey(TransactionTypeRow.code);
    }
    table TRANSACTION_TYPE_CATEGORY(TransactionTypeCategory) {
        primarykey(TransactionTypeCategory.typeCode, TransactionTypeCategory.categoryCode);
    }
}

scope {
    local {
        repository rows using journalRecords readAllTransactionTypes;
        repository rows where (code >= plan.startCode) using journalRecords readForwardTransactionTypes;
        repository rows where (code < plan.startCode) using journalRecords readPreviousTransactionTypes;
        repository row where (code == row.code) using journalRecords for update optional lockTransactionType;
        repository categories where (typeCode == row.code) using journalRecords readDependentTypeCategories;
        at resource(carddemoDb) persist row upsert keys (code) saveTransactionType;
        at resource(carddemoDb) persist row delete keys (code) removeTransactionType;
    }
}

map TRANSACTION_TYPE {
    code = String(2) code;
    description = String(50) description;
}

map TRANSACTION_TYPE_CATEGORY {
    typeCode = String(2) typeCode;
    categoryCode = String(4) categoryCode;
    description = String(50) description;
}
