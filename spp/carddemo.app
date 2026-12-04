domain carddemo;

application cardDemo {
    environment testing {
        deploy carddemo;
        transactions {
            mode: LOCAL;
            resource: carddemoDb;
        }
    }
}
